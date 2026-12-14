"""Legacy project to workspace migration (Increment 1 slice 4; AC-1.5).

A legacy project keeps its current assets and relationships plus up to 25 snapshots. ``migrate_project`` replays
the snapshots in creation order and then the current state as one linear chain of revisions on ``main``. Content
addressing does the sharing: a snapshot identical to the previous state is an empty change set and maps to the
same revision, and identical content anywhere in the chain gets the same manifest. Every step uses an
idempotency key derived from the project and snapshot, so re-running the migration replays the first outcome.
The target branch must be empty.

``equivalence`` checks the migrated model against the legacy engine: for every single failure, the affected set
the F1 engine computes on the migrated entities must equal ``core.impact`` on the legacy records.
"""
from .. import core
from ..engines import logical
from . import entities as E



def entities_from_legacy(assets, relationships):
    out = {}
    for a in assets:
        e = E.normalize({"kind": "asset", "id": a["asset_id"], "attrs": {k: v for k, v in a.items() if k != "asset_id"},
                         "provenance": {"migrated_from": "legacy-project"}})
        out[E.key("asset", e["id"])] = e
    for r in relationships:
        rid = E.relationship_id(r["source_id"], r["target_id"], r["relation_type"])
        e = E.normalize({"kind": "relationship", "id": rid, "attrs": {"group": r.get("group", "")},
                         "provenance": {"migrated_from": "legacy-project"}})
        out[E.key("relationship", rid)] = e
    return out


def replace_ops(current, target):
    """Operations that turn ``current`` into ``target`` (puts for new or changed entities, removes for the rest)."""
    ops = [{"op": "put", "entity": e} for k, e in sorted(target.items()) if current.get(k) != e]
    ops += [{"op": "remove", "kind": e["kind"], "id": e["id"]} for k, e in sorted(current.items()) if k not in target]
    return ops


def migrate_project(models, ws, project, *, author="migration", branch="main"):
    """Returns {"snapshots": {snapshot_id: revision_id}, "current": revision_id, "revisions": [...]}."""
    steps = sorted(project.get("snapshots", {}).items(), key=lambda kv: (kv[1].get("created", ""), kv[0]))
    steps.append(("current", {"assets": project["assets"], "relationships": project["relationships"]}))
    # The chain is always planned from an empty branch. On a re-run every step replays its idempotency key, so the
    # migration returns the first outcome; into a branch that already holds other content it fails with HeadMoved.
    head, current = None, {}
    mapping, revisions = {}, []
    for sid, snap in steps:
        target = entities_from_legacy(snap["assets"], snap["relationships"])
        ops = replace_ops(current, target)
        if ops:
            r = models.commit(ws, ops, author=author, expected_head=head, branch=branch,
                              idempotency_key="legacy:" + project["id"] + ":" + sid)
            if r["status"] == "committed" and r["revision"] != head:
                head = r["revision"]
                if not r.get("replayed"):
                    revisions.append(head)
            current = target
        mapping[sid] = head
    return {"snapshots": {k: v for k, v in mapping.items() if k != "current"}, "current": mapping["current"], "revisions": revisions}


def affected_sets(assets, relationships):
    """{failed asset: affected set} from the legacy engine, for every single failure."""
    return {a["asset_id"]: set(core.impact(assets, relationships, [a["asset_id"]])["affected"]) for a in assets}


def equivalence(assets, relationships, migrated):
    """Mismatches between the legacy engine and the F1 engine on the migrated entities, over all single failures."""
    legacy = affected_sets(assets, relationships)
    m = logical.Model(migrated)
    mismatches = []
    for failed, want in sorted(legacy.items()):
        got = set(m.state({failed: logical.DOWN})["paths"])
        if got != want:
            mismatches.append({"failed": failed, "legacy": sorted(want), "migrated": sorted(got)})
    return mismatches
