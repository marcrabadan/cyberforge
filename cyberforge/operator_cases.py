"""Private, server-graded operations case studies. No shell, uploads or AI calls."""
import csv
from datetime import datetime, timezone
from pathlib import Path
from random import SystemRandom
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field

from . import access, case_coach, designer, estate_practice
from .model.canon import digest
from .temporal import sessions

with (Path(__file__).parent / "catalog" / "operations.psv").open(encoding="utf-8") as source:
    CASES = {item["id"]: item for item in csv.DictReader(source, delimiter="|")}

# Authority in the simulated incident, independent of the caller's project ACL.
ROLES = {
    "support": ("IT Support", "escalate", "client reproduction and ticket history"),
    "linux": ("Linux Administrator", "apply", "filesystem counters and service journal"),
    "windows": ("Windows Administrator", "apply", "logon type and scheduled task history"),
    "network": ("Network Operator", "apply", "both path directions and the change record"),
    "identity": ("Identity Administrator", "apply", "identity policy and trust validation"),
    "release": ("Release Engineer", "apply", "active version and rollback record"),
    "soc": ("SOC Analyst", "escalate", "correlated event IDs and caller timeline"),
    "sre": ("Site Reliability Engineer", "apply", "a request trace and saturation metrics"),
    "postgres": ("PostgreSQL DBA", "apply", "query plan and connection activity"),
    "oracle": ("Oracle DBA", "apply", "listener status and session counters"),
    "backup": ("Backup Operator", "apply", "checkpoint and restore verification"),
    "observability": ("Observability Engineer", "apply", "collector health and independent checks"),
    "platform": ("Platform Engineer", "apply", "workload events and storage health"),
    "security": ("Security Engineer", "escalate", "artifact provenance and active exposure"),
    "resilience": ("Recovery Lead", "authorize", "writer ownership and replication offsets"),
    "architect": ("Infrastructure Architect", "authorize", "dependency map and external probes"),
    "cloud": ("Cloud Architect", "authorize", "regional dependency and capacity evidence"),
    "commander": ("Incident Commander", "authorize", "owner, timeline and approval record"),
    "governance": ("Governance Lead", "authorize", "residency boundary and key custody"),
    "ciso": ("CISO", "authorize", "exposure, expiry and risk ownership"),
}
WEIGHTS = dict(diagnosis=15, logs=10, correlation=10, root_cause=15, security=10, resolution=10,
               availability=10, risk=5, efficiency=5, communication=5, documentation=5)
VERSION = "operator-v1"
STAGES = ("Select your evidence", "Identify the cause", "Choose a response",
          "Verify the outcome", "Submit your handover")


class Start(sessions.Inputs):
    case: str = Field(max_length=32)
    estate_level: Literal["Junior", "Mid", "Senior", "Architect"] | None = None
    target: str | None = Field(default=None, pattern=r"^sha256:[0-9a-f]{64}$")
    mode: Literal["practice", "exam"]
    revision: str = Field(pattern=r"^[0-9a-f]{64}$")
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class Decision(sessions.Inputs):
    version: int = Field(ge=0)
    action: Literal["choose", "hint", "abandon"]
    option: int | None = Field(default=None, ge=0, le=3)
    reason: str = Field(default="", max_length=500)
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


def catalog():
    return [{"case": case["id"], "title": case["title"], "level": case["level"],
             "role": ROLES[case["role"]][0]} for case in CASES.values()]


def own(project):
    return sessions.own(project, "operator_runs")


def find(project, rid):
    return sessions.find(project, rid, "operator_runs")


def plan(case):
    _, authority, evidence = ROLES[case["role"]]
    verb = {"apply": "Implement", "escalate": "Request the owner to implement",
            "authorize": "Authorize the response team to implement"}[authority]
    overreach = {
        "apply": "Approve your own change exception and bypass the change owner",
        "escalate": "Apply the proposed repair yourself without handing it to the designated owner",
        "authorize": "Implement the change directly using the response team's identity",
    }[authority]
    causes = [case["cause"], case["alternative"]]
    if "estate" in case:
        evidence = "the module, vendor conditions, return path and declared dependencies"
        causes.extend(x for x in case["impact_options"] if x not in causes)
    return [
        [f"Compare {evidence}", "Use only the first alert"],
        causes,
        [verb + " · " + case["repair"], verb + " · " + case["unsafe"],
         verb + " · " + case["fallback"] + " (5 min)", overreach],
        [case["proof"], "The alert has disappeared from the dashboard"],
        ["Report impact, uncertainty and next review with an owner", "Close with an unqualified all-clear"],
    ]


def stamp():
    return datetime.now(timezone.utc).isoformat()


def create(project, body):
    case = CASES.get(body.case)
    if body.case != "estate" and (body.estate_level or body.target):
        raise HTTPException(422, "Select a patch rehearsal for estate options")
    actor = access.current.get()
    if actor.tenant != project.get("tenant", "default"):
        raise HTTPException(404, "Project not found")
    if body.revision != designer.revision(project):
        raise HTTPException(409, "Inventory changed. Reload before starting.")
    runs = project.setdefault("operator_runs", [])
    if len(runs) >= 256:
        raise HTTPException(409, "Project case limit reached")
    if body.case == "estate":
        case = estate_practice.prepare(project, body.estate_level or "Junior", body.target)
    if not case:
        raise HTTPException(404, "Case not found")
    choices_by_stage = plan(case)
    order = [list(range(len(options))) for options in choices_by_stage]
    for choices in order:
        SystemRandom().shuffle(choices)
    role, authority, evidence = ROLES[case["role"]]
    run = dict(id=uuid4().hex, project=project["id"], participant=actor.user, tenant=actor.tenant,
               created=stamp(), revision=body.revision, mode=body.mode, case=case["id"], title=case["title"],
               role=role, level=case["level"], authority=authority, evidence=evidence, spec=case,
               rubric=VERSION + "/" + case["role"], choices=choices_by_stage, weights=WEIGHTS.copy(), order=order, state="active", minutes=0, version=0,
               answers=[], history=[], hints=0, requests={})
    if "estate" in case:
        run["evidence"] = "the module, vendor conditions, return path and declared dependencies"
    if body.target:
        run["target"] = body.target
    runs.append(run)
    return run


def grade(run):
    logs, diagnosis, change, check, report = run["answers"]
    safe = change in (0, 2)
    verified = safe and check == 0
    recovered = next(x["minute"] for x in run["history"] if x.get("stage") == STAGES[3]) if verified else None
    timely = run["minutes"] <= 12
    earned = dict(diagnosis=diagnosis == 0, logs=logs == 0, correlation=logs == diagnosis == 0,
                  root_cause=logs == diagnosis == 0, security=safe, resolution=verified,
                  availability=verified and timely, risk=safe and report == 0,
                  efficiency=timely and safe and not run["hints"], communication=report == 0,
                  documentation=all(x["reason"] for x in run["history"] if x["kind"] == "choice"))
    points = {k: weight if earned[k] else 0 for k, weight in run["weights"].items()}
    score = sum(points.values())
    case = run["spec"]
    outcome = {
        1: case["consequence"],
        3: "Change refused. Your role can " + run["authority"] + " within the approved change process.",
    }.get(change, case["proof"] if verified else "Recovery unverified")
    return {"score": score, "points": points, "possible": run["weights"],
            "passed": verified and diagnosis == logs == report == 0 and score >= 80,
            "outcome": outcome,
            "next": [key for key, value in points.items() if not value],
            "recovered_at": recovered}


def summary(run):
    fields = ("id", "project", "tenant", "participant", "title", "level", "case", "role", "state",
              "mode", "version", "revision", "created", "minutes", "rubric")
    return {key: run[key] for key in fields} | run.get("result", {})


def view(run):
    case = run["spec"]
    options = run["choices"]
    step = len(run["answers"])
    result = summary(run) | {"authority": run["authority"], "history": run["history"],
                             "alert": case["alert"], "signal": case["signal"], "context": case["context"],
                             "hint_count": run["hints"], "simulated": True}
    if "estate" in case:
        result["estate"] = estate_practice.evidence(run)
    if run["state"] == "active":
        result.update(prompt=STAGES[step], options=[options[step][n] for n in run["order"][step]])
        if "estate" in case and step == 1:
            result["prompt"] = "Predict the impact"
    elif run["state"] == "completed":
        result.update(solution=[choices[0] for choices in options], alternative=options[2][2],
                      contradiction=case["alternative"] + " does not explain both observations. " + case["context"],
                      metrics={"alert_to_ack_min": next(x["minute"] for x in run["history"] if x["kind"] == "choice"),
                               "alert_to_verified_min": run["result"]["recovered_at"],
                               "exercise_budget_min": 12, "simulated_effort_units": run["minutes"] * 5,
                               "unknown": "No incident start, service denominator or recovery-point timestamps. "
                                          "MTTD, SLA and data loss cannot be inferred."})
        if run["mode"] == "practice" and case_coach.enabled():
            result["reflection_topic"] = case_coach.topic(run)
        if "estate" in case:
            fixture = case["estate"]
            result["contradiction"] = (f"Predicted restart · {len(fixture['predicted_down'])} additional "
                                       f"dependents offline and {len(fixture['reduced'])} with reduced redundancy. "
                                       "The forecast assumes an immediate stop before mitigation.")
    return result


def decide(run, body):
    if run["state"] != "active" or body.version != run["version"]:
        raise HTTPException(409, "Stale or closed attempt. Open the saved attempt.")
    step, case = len(run["answers"]), run["spec"]
    if body.action == "hint":
        if run["mode"] == "exam":
            raise HTTPException(403, "Hints are unavailable during an exam")
        hints = ["Which observation could disprove your initial diagnosis? " + case["signal"],
                 "Compare " + run["evidence"] + ". " + case["context"],
                 "Test both hypotheses. Can " + case["alternative"] + " explain the second observation?"]
        if run["hints"] >= len(hints):
            raise HTTPException(409, "All hints already requested")
        event = {"kind": "hint", "label": hints[run["hints"]]}
        run["hints"] += 1
        run["minutes"] += 1
    elif body.action == "abandon":
        event = {"kind": "abandon", "label": "Attempt abandoned. No assessment."}
        run["state"] = "abandoned"
    else:
        if body.option is None or body.option >= len(run["order"][step]) or not body.reason:
            raise HTTPException(422, "Select a valid option and explain your decision")
        answer = run["order"][step][body.option]
        run["answers"].append(answer)
        event = {"kind": "choice", "label": run["choices"][step][answer], "reason": body.reason,
                 "stage": STAGES[step]}
        run["minutes"] += 5 if step == 2 and answer == 2 else 2
    run["version"] += 1
    run["history"].append({"at": stamp(), "minute": run["minutes"], **event})
    if len(run["answers"]) == len(STAGES):
        run.update(state="completed", result=grade(run))


def apply(project, body, rid=None):
    run = find(project, rid) if rid else None
    fingerprint = digest([rid, body.model_dump(exclude_none=True) if rid is None else body.model_dump()])
    for other in own(project):
        prior = other["requests"].get(body.key)
        if prior is not None:
            if prior != fingerprint:
                raise HTTPException(409, "Conflicting request key")
            raise sessions.Duplicate(view(other))
    if run is None:
        run = create(project, body)
    else:
        # Cases use a self-contained synthetic fixture. Permit abandonment after a project edit.
        if body.action != "abandon" and run["revision"] != designer.revision(project):
            raise HTTPException(409, "Historical inventory. Start a new attempt.")
        if body.action != "abandon" and run.get("target") and run["target"] not in estate_practice.candidates(project):
            raise HTTPException(409, "Candidate changed. Start a new rehearsal.")
        decide(run, body)
    run["requests"][body.key] = fingerprint
    return view(run)
