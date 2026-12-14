"""Versioned validation profiles (CHANGE_VALIDATION §4.1). Increment 1 ships the F0/F1 profile; the network
profile is declared so preflight can name what it is missing until Increment 2 delivers F2."""
PROFILES = {
    ("service-change", 1): [
        {"id": "model.integrity", "gating": True},
        {"id": "invariants", "gating": True},
        {"id": "service.impact", "gating": True},
        {"id": "spof.delta", "gating": False},
        {"id": "lint.anti_affinity", "gating": False},
    ],
    ("network-change", 1): [
        {"id": "model.integrity", "gating": True},
        {"id": "reachability.declared_flows", "gating": True, "min_fidelity": "F2"},
        {"id": "invariants", "gating": True},
        {"id": "service.impact", "gating": False},
        {"id": "spof.delta", "gating": False},
    ],
}

def get(profile_id, version):
    try:
        return PROFILES[(profile_id, version)]
    except KeyError:
        raise ValueError("Unknown profile " + str(profile_id) + "@" + str(version)) from None
