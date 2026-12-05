"""DATA-01 reference model: workspace-scoped immutable storage with pins (TARGET_ARCHITECTURE §6.4
as corrected in Project Phase 3.1).

Project Phase 4 profile: objects are owned by one workspace, there is no cross-workspace or
cross-tenant deduplication, and destructive GC is DISABLED (`gc()` only reports candidates).
`safe_sweep` models the gated later protocol: the sweep re-checks references under the same
workspace serialization domain immediately before each irreversible delete.

`TenantSharedNaiveStore` reproduces the Phase 2 design that DATA-01 refuted.
"""
import hashlib


def h(data):
    return hashlib.sha256(data).hexdigest()


class WorkspaceStore:
    destructive_gc = False

    def __init__(self):
        self.objects, self.refs = {}, {}

    def put(self, ws, data):
        d = h(data)
        self.objects.setdefault((ws, d), data)
        return d

    def bind(self, ws, ref, digest):
        if (ws, digest) not in self.objects:
            raise KeyError("object must be uploaded into the binding workspace")
        self.refs.setdefault((ws, digest), set()).add(ref)

    def unbind(self, ws, ref, digest):
        self.refs.get((ws, digest), set()).discard(ref)

    def read(self, ws, digest):
        data = self.objects[(ws, digest)]
        assert h(data) == digest
        return data

    def mark(self, ws):
        return {k for k in self.objects if k[0] == ws and not self.refs.get(k)}

    def gc(self, ws):
        """Project Phase 4: report only."""
        return {"deleted": [], "candidates": sorted(d for _, d in self.mark(ws)), "destructive": self.destructive_gc}

    def safe_sweep(self, ws, marked):
        """Gated protocol (not enabled in Project Phase 4): final re-check per object."""
        deleted = []
        for key in sorted(marked):
            if key[0] == ws and not self.refs.get(key):
                del self.objects[key]
                deleted.append(key[1])
        return deleted

    def delete_workspace(self, ws):
        for k in [k for k in self.objects if k[0] == ws]:
            del self.objects[k]
            self.refs.pop(k, None)


class TenantSharedNaiveStore:
    """Phase 2 design: tenant-wide dedup, workspace-local lock, sweep without a final re-check."""

    def __init__(self):
        self.objects, self.refs = {}, {}

    def put(self, tenant, data):
        d = h(data)
        self.objects.setdefault((tenant, d), data)
        return d

    def bind(self, tenant, ws, ref, digest):
        self.refs.setdefault((tenant, digest), set()).add((ws, ref))

    def mark(self, tenant):
        return {k for k in self.objects if k[0] == tenant and not self.refs.get(k)}

    def sweep(self, marked):
        for k in marked:
            self.objects.pop(k, None)

    def readable(self, tenant, digest):
        return (tenant, digest) in self.objects
