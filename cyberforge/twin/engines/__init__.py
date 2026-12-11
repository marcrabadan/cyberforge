"""Static engine registry (ADR-0014 as simplified for Project Phase 4): compiled in, no plugin or
entry-point loading. A result is identified by (question, effective-state digest, engine version)."""
from . import f1, l2, l3

REGISTRY = {
    l2.VERSION: l2,
    f1.VERSION: f1,
    l3.TABLE_VERSION: l3,
    l3.BATFISH_VERSION: l3,
}


def require(version):
    if version not in REGISTRY:
        raise LookupError(f"engine {version} is not registered; replay refused")
    return REGISTRY[version]
