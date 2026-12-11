"""F1 logical engine: service dependency and quorum (E06). Three-valued.

A provider serves a client when it is running AND its access to its gateway (L2) holds AND the
client's access to its gateway (L2) holds AND the required flow is permitted in both directions
(L3). A service is UP when at least `quorum` providers are proven to serve, DOWN when even all
unknown providers could not reach the quorum, and UNKNOWN otherwise. Every answer carries the
causal chain of the facts it used.
"""
VERSION = "f1-quorum@1"
YES, NO, UNKNOWN = "YES", "NO", "UNKNOWN"


def conj(values):
    vals = [v for v, _ in values]
    if NO in vals:
        return NO, [why for v, why in values if v == NO]
    if UNKNOWN in vals:
        return UNKNOWN, [why for v, why in values if v == UNKNOWN]
    return YES, [why for _, why in values]


def service_state(providers, quorum):
    """providers: {name: (YES|NO|UNKNOWN, [causes])} -> (UP|DOWN|UNKNOWN, serving, causes)."""
    yes = sorted(p for p, (v, _) in providers.items() if v == YES)
    unk = sorted(p for p, (v, _) in providers.items() if v == UNKNOWN)
    if len(yes) >= quorum:
        state = "UP"
    elif len(yes) + len(unk) < quorum:
        state = "DOWN"
    else:
        state = "UNKNOWN"
    causes = [c for p in sorted(providers) for c in providers[p][1]] if state != "UP" else []
    return state, yes, causes


def both(*states):
    """served = AND of service states (UP/DOWN/UNKNOWN)."""
    if "DOWN" in states:
        return "DOWN"
    if "UNKNOWN" in states:
        return "UNKNOWN"
    return "UP"
