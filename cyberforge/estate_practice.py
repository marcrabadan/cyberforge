"""Bounded change rehearsals. Derive a private fixture from the same model as Impact."""
from fastapi import HTTPException

from . import core, correlation
from .model.canon import digest

SIZES = {"Junior": 4, "Mid": 16, "Senior": 48, "Architect": 128}
VERSION = "estate-v1"


def candidates(project):
    return {digest(row): row for row in correlation.findings(project)
            if row["status"] == "candidate" and row.get("version") and row.get("fixed_version")
            and row["fixed_version"] != row["version"]}


def sample(level):
    count = SIZES[level]
    ids = ["gateway", "orders", "pilot", "ledger"]
    if count > 4:
        ids.append("peer")
    ids.extend(f"client-{i:03d}" for i in range(count - len(ids)))
    assets = [{"asset_id": name, "criticality": 5 if name == "orders" else 3} for name in ids]
    links = []

    def requires(src, dst, group=""):
        links.append(dict(source_id=src, target_id=dst, relation_type="depends_on", group=group))

    requires("gateway", "orders")
    requires("orders", "pilot", "workers" if count > 4 else "")
    if count > 4:
        requires("orders", "peer", "workers")
        requires("peer", "ledger")
    requires("pilot", "ledger")
    for client in ids[5:]:
        requires(client, "gateway")
    finding = dict(asset_id="pilot", product="Demo Runtime", version="1.0", fixed_version="1.1",
                   advisory_id="CF-DEMO-7", source="Synthetic", status="candidate")
    return assets, links, finding


def prepare(project, level, target):
    if target:
        finding = candidates(project).get(target)
        if not finding:
            raise HTTPException(409, "Candidate changed or unavailable. Refresh before starting.")
        assets, links = project["assets"], project["relationships"]
        if len(assets) > 500 or len(links) > 2000:
            raise HTTPException(422, "Practice is limited to 500 assets and 2,000 links.")
    else:
        assets, links, finding = sample(level)
    pilot = finding["asset_id"]
    # One concurrent fault in a declared sibling for advanced variants, when one exists.
    groups = {(r["source_id"], r["group"]) for r in links
                     if r["target_id"] == pilot and r.get("group") and r["relation_type"] in core.PROPAGATING}
    peers = sorted({r["target_id"] for r in links if r["target_id"] != pilot
                    and (r["source_id"], r.get("group")) in groups and r["relation_type"] in core.PROPAGATING})
    advanced = level in ("Senior", "Architect")
    faults = peers[:1] if advanced else []
    projected = core.impact(assets, links, [pilot, *faults])
    before = core.impact(assets, links, faults)["affected"] if faults else []
    affected = sorted(set(projected["affected"]) - {pilot} - set(before))
    newly_down = set(projected["affected"]) - set(before)
    reduced = sorted({r["asset_id"] for r in projected["redundancy"]["reduced"]
                      if newly_down.intersection(r["unavailable"])})
    states = ["Additional dependent outage", "Reduced redundancy without a new outage",
              "No new dependent impact established"]
    state = 0 if affected else 1 if reduced else 2
    scope = "Project" if target else "Synthetic"
    facts = {k: finding[k] for k in ("asset_id", "product", "version", "fixed_version", "advisory_id", "source", "status")}
    # Retain only the dependency slice and identifiers needed for replay and reporting.
    relevant_ids = set(affected + reduced)
    relevant = [r for r in links if r["source_id"] in relevant_ids
                and r["relation_type"] in core.PROPAGATING]
    selected = sorted(relevant, key=lambda x: (x["target_id"] != pilot, x["source_id"], x["target_id"]))
    fixture = dict(version=VERSION, source=scope, assets=len(assets), links=len(links), candidate=facts,
                   concurrent_faults=faults, already_down=before, predicted_down=affected, reduced=reduced,
                   assumptions=core.ASSUMPTIONS, dependencies=[{k: r.get(k, "") for k in
                       ("source_id", "target_id", "relation_type", "group")} for r in selected[:40]],
                   omitted_links=max(0, len(selected)-40))
    verdict = states[state]
    challenge = ("Preserve service while the peer is under repair. " if faults else "")
    if level == "Architect":
        challenge += "The business permits no unplanned interruption. Obtain change approval first. "
    version = finding["version"]
    fixed = finding["fixed_version"]
    safe = "Restore the peer first, " if faults else ""
    safe += "test rollback, isolate the pilot and verify activation in an approved window"
    if affected and not faults:
        safe = "Arrange a reviewed outage or replacement capacity before the pilot restart"
    case = dict(id="estate", level=level, title=f"{scope} patch rehearsal · {pilot}",
                role="architect" if level == "Architect" else "platform",
                alert=challenge+f"Predict dependent impact if {pilot} stops now. "
                      "The version match is a candidate. All runtime responses are fictional.",
                signal=f"{finding['advisory_id']} · {finding['product']} {version} → {fixed}",
                context=f"{len(assets)} assets · {len(links)} links · other direct faults: "
                        + (", ".join(faults) or "none") + ". Check mandatory dependencies and any-of groups.",
                cause=verdict, alternative=states[(state+1) % 3], repair=safe[0].upper()+safe[1:],
                unsafe="Restart immediately before checking the running module, capacity or recovery point",
                fallback="Build a compatible replacement, verify the migration and switch with a tested rollback",
                consequence="Pilot failed validation. Rollback restored the old runtime. Candidate remains open.",
                proof=f"Check active {fixed}, positive and negative probes, and acknowledged receipts",
                estate=fixture, impact_options=states)
    return case


def evidence(run):
    estate = run["spec"]["estate"]
    answers = run["answers"]
    row = estate["candidate"]
    staged = len(answers) >= 3 and answers[2] in (0, 2)
    rollback = len(answers) >= 3 and answers[2] == 1
    verified = staged and len(answers) >= 4 and answers[3] == 0
    public = {k: v for k, v in estate.items() if k not in ("predicted_down", "reduced")}
    if run["mode"] == "exam" and run["state"] != "completed":
        return dict(public, change="Outcome withheld", installed="Undisclosed", running="Undisclosed",
                    exposure="Inventory candidate unchanged. No real action taken.")
    if run["state"] == "completed":
        public.update(predicted_down=estate["predicted_down"], reduced=estate["reduced"])
    public.update(installed=row["fixed_version"] if staged else row["version"],
                  running=row["fixed_version"] if verified else row["version"],
                  change="Verified in simulation" if verified else "Rolled back" if rollback else
                         "Staged only" if staged else "Unchanged",
                  exposure="Inventory candidate unchanged. No real action taken.")
    return public
