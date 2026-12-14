"""Retention and pinned storage for the versioned model (Increment 1 slice 8; AC-1.25, AC-1.53).

Content (entity versions, manifest pages, manifests) is keyed by (workspace, digest): identical content in two
workspaces is two rows, and row-level security keeps a workspace from binding another's. Revisions are immutable.

A revision is **pinned** when it is a branch head, the base of a change set, a revision a validation run names
(its candidate or baseline), or a revision a recorded change names (base or candidate); every ancestor of a pinned
revision is pinned too, so history stays verifiable. A manifest is pinned when a pinned revision or a run envelope
names it, a page when a pinned manifest lists it, an entity version when a pinned page maps to it. Everything else
is collectable.

``plan`` only reports. ``sweep`` deletes, and only when the gate is open: the ``CYBERFORGE_MODEL_GC_SWEEP=1``
setting (a test or operator build; destructive collection is off by default). The sweep runs through the migration
identity in one transaction holding the workspace's collector lock exclusively; every binder (``commit``, ``fork``)
holds it shared, so no materialization can deduplicate onto content the sweep is deleting, and the plan the sweep
executes is computed under the lock. Branches are retired with ``retire_branch`` (never ``main``).
"""
import os

from .store import GC_LOCK

GATE = "CYBERFORGE_MODEL_GC_SWEEP"


class SweepDisabled(Exception):
    pass


def _pins(c, ws):
    """Pinned revision ids (as text) and the run-envelope manifest ids, read through the migration identity."""
    roots = {r for (r,) in c.execute("SELECT head::text FROM model.branch WHERE workspace=%s", (ws,))}
    roots |= {r for (r,) in c.execute("SELECT base_revision::text FROM model.change_set WHERE workspace=%s AND base_revision IS NOT NULL", (ws,))}
    manifests = set()
    if c.execute("SELECT to_regclass('twin.run_envelope')").fetchone()[0]:
        for rev, base, man, base_man in c.execute(
                "SELECT envelope->>'revision_id', envelope->>'baseline_revision_id', envelope->>'manifest_id', "
                "envelope->>'baseline_manifest_id' FROM twin.run_envelope WHERE workspace=%s", (ws,)):
            roots |= {x for x in (rev, base) if x}
            manifests |= {x for x in (man, base_man) if x}
    if c.execute("SELECT to_regclass('twin.change')").fetchone()[0]:
        for base, cand in c.execute("SELECT base_revision::text, candidate_revision::text FROM twin.change WHERE workspace=%s", (ws,)):
            roots |= {x for x in (base, cand) if x}
    parent = dict(c.execute("SELECT id::text, parent::text FROM model.revision WHERE workspace=%s", (ws,)).fetchall())
    live, stack = set(), [r for r in roots if r in parent]
    while stack:
        r = stack.pop()
        if r in live:
            continue
        live.add(r)
        if parent.get(r):
            stack.append(parent[r])
    return live, set(parent), manifests


def plan(admin, ws):
    """What a sweep would collect, without deleting anything."""
    live, every, envelope_manifests = _pins(admin, ws)
    rev_manifest = dict(admin.execute("SELECT id::text, manifest_id FROM model.revision WHERE workspace=%s", (ws,)).fetchall())
    live_manifests = {rev_manifest[r] for r in live} | envelope_manifests
    manifests = dict(admin.execute("SELECT id, pages FROM model.manifest WHERE workspace=%s", (ws,)).fetchall())
    live_pages = {d for m in live_manifests if m in manifests for d in manifests[m].values()}
    pages = dict(admin.execute("SELECT digest, entries FROM model.manifest_page WHERE workspace=%s", (ws,)).fetchall())
    live_versions = {v for p in live_pages if p in pages for v in pages[p].values()}
    versions = {d for (d,) in admin.execute("SELECT digest FROM model.entity_version WHERE workspace=%s", (ws,))}
    return {"workspace": ws,
            "revisions": sorted(every - live), "manifests": sorted(set(manifests) - live_manifests),
            "pages": sorted(set(pages) - live_pages), "entity_versions": sorted(versions - live_versions),
            "pinned": {"revisions": len(live), "manifests": len(live_manifests & set(manifests)),
                       "pages": len(live_pages & set(pages)), "entity_versions": len(live_versions & versions)}}


def sweep(admin, ws, *, before_delete=None):
    """Collect what ``plan`` reports, under the exclusive collector lock. Refused unless the gate is open.
    ``before_delete(report)`` is a test hook called with the plan computed under the lock."""
    if os.environ.get(GATE) != "1":
        raise SweepDisabled("destructive collection is disabled; plan() reports what it would collect")
    with admin.transaction():
        admin.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (GC_LOCK + ws,))
        report = plan(admin, ws)
        if before_delete:
            before_delete(report)
        if report["revisions"]:
            admin.execute("DELETE FROM model.revision WHERE workspace=%s AND id::text = ANY(%s)", (ws, report["revisions"]))
        for table, column, key in (("manifest", "id", "manifests"), ("manifest_page", "digest", "pages"),
                                   ("entity_version", "digest", "entity_versions")):
            if report[key]:
                admin.execute(f"DELETE FROM model.{table} WHERE workspace=%s AND {column} = ANY(%s)", (ws, report[key]))
    return report


def retire_branch(admin, ws, name):
    """Remove a branch pointer (its revisions stay until no pin holds them and a sweep runs)."""
    if name == "main":
        raise ValueError("the main branch cannot be retired")
    with admin.transaction():
        admin.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("model.branch:" + ws + ":" + name,))
        admin.execute("DELETE FROM model.branch WHERE workspace=%s AND name=%s", (ws, name))


def delete_workspace(admin, ws):
    """Erase one workspace's model rows (through the migration identity). Another workspace's identical content
    is its own rows and stays readable."""
    with admin.transaction():
        admin.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (GC_LOCK + ws,))
        for t in ("branch", "revision", "change_set", "manifest", "manifest_page", "entity_version"):
            admin.execute(f"DELETE FROM model.{t} WHERE workspace=%s", (ws,))
        admin.execute("DELETE FROM model.workspace WHERE id=%s", (ws,))
