"""Legacy result envelope (Increment 0 subset of SIMULATION_FIDELITY §4).

Every legacy analytical response carries the inputs it was computed from, the engine and fidelity
level, its assumptions, and what it did not evaluate. The full envelope (revisions, manifests,
coverage, sealed terminal state) arrives with the Increment 1 model and engine contract."""
import hashlib
import json
from datetime import datetime, timezone

SCHEMA = "cyberforge/legacy-envelope/v1"
ENGINE = {"name": "legacy-logical", "version": "1.0.0"}
# What each legacy analysis is, at which fidelity, and what it never evaluates.
KINDS = {
    "simulation": {"fidelity": {"service.impact": "F1"},
                   "not_evaluated": [{"check": "network.reachability", "reason": "no configuration-derived engine in the legacy model", "gating": False},
                                     {"check": "capacity", "reason": "redundancy members are assumed to have enough capacity", "gating": False},
                                     {"check": "timing", "reason": "failover is assumed instantaneous", "gating": False}]},
    "resilience_assessment": {"fidelity": {"service.impact": "F1", "controls.declared": "F0"},
                              "not_evaluated": [{"check": "controls.enforcement", "reason": "control states are declared, not observed", "gating": False},
                                                {"check": "network.reachability", "reason": "no configuration-derived engine in the legacy model", "gating": False}]},
    "architecture_compare": {"fidelity": {"service.impact": "F1"},
                             "not_evaluated": [{"check": "capacity", "reason": "alternatives are assumed to have enough capacity", "gating": False},
                                               {"check": "cost", "reason": "not modelled", "gating": False}]},
    "patch_plan": {"fidelity": {"vulnerability.match": "F0", "service.impact": "F1"},
                   "not_evaluated": [{"check": "vulnerability.applicability", "reason": "exact product and version text matches only; vendor applicability is not verified", "gating": False},
                                     {"check": "maintenance.timing", "reason": "maintenance is modelled as the asset being offline; no waves or durations", "gating": False}]},
}

def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(raw.encode()).hexdigest()

def legacy(kind, inputs, assumptions=(), unknowns=()):
    spec = KINDS[kind]
    return {"schema": SCHEMA, "analysis": kind, "engines": [dict(ENGINE)], "fidelity": dict(spec["fidelity"]),
            "inputs": inputs, "inputs_digest": digest(inputs),
            "assumptions": [{"text": a, "source": "engine"} if isinstance(a, str) else a for a in assumptions],
            "unknowns": list(unknowns), "not_evaluated": [dict(x) for x in spec["not_evaluated"]],
            "generated_at": datetime.now(timezone.utc).isoformat()}
