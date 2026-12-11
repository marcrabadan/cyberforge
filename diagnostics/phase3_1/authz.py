"""SEC-01 reference model: workspace-scoped authorization across enqueue, claim, publish, cache,
download and export (SECURITY_AND_ISOLATION §3.1 as corrected in Project Phase 3.1).

  * A tenant claim never authorizes a workspace action. Every check is (principal, workspace,
    action) against the grant in force at that moment.
  * A job is bound to (tenant, workspace, actor, purpose). Every input and output reference must
    belong to that workspace; a foreign reference resolves as not-found (no existence disclosure).
  * The grant is re-checked at claim (revoked -> job REVOKED, nothing executes) and at publication
    (revoked -> nothing becomes visible). Downloads and export links are authorized at access time.
  * Caches are keyed by workspace; there is no cross-workspace reuse in Project Phase 4.
"""
from threading import Lock


ROLE_ACTIONS = {"reader": {"read", "download"}, "editor": {"read", "download", "run"},
                "approver": {"read", "download", "approve"}}


class World:
    def __init__(self, workspaces, grants):
        self._lock = Lock()
        self.ws_tenant = dict(workspaces)               # workspace -> tenant
        self.grants = {(p, w): r for p, w, r in grants}  # (principal, workspace) -> role
        self.revoked = {}                                # (principal, workspace) -> time
        self.jobs, self.artifacts, self.cache, self.links, self.effects = {}, {}, {}, {}, []

    def allowed(self, principal, ws, action, t):
        role = self.grants.get((principal, ws))
        if role is None or action not in ROLE_ACTIONS[role]:
            return False
        r = self.revoked.get((principal, ws))
        return r is None or t < r

    def revoke(self, principal, ws, t):
        with self._lock:
            self.revoked[(principal, ws)] = t

    def _refs_ok(self, ws, refs):
        return all(self.artifacts.get(r, {}).get("workspace") == ws for r in refs)

    def enqueue(self, job_id, actor, ws, refs, t, cache_key=None):
        refs = tuple(refs)
        with self._lock:
            if not self.allowed(actor, ws, "run", t) or not self._refs_ok(ws, refs):
                return "DENY"
            binding = {"actor": actor, "workspace": ws, "tenant": self.ws_tenant[ws],
                       "refs": refs, "cache_key": cache_key}
            prior = self.jobs.get(job_id)
            if prior is not None:
                return "ALLOW" if all(prior[k] == v for k, v in binding.items()) else "DENY"
            self.jobs[job_id] = {**binding, "state": "queued"}
            return "ALLOW"

    def claim(self, job_id, t):
        with self._lock:
            j = self.jobs.get(job_id)
            if j is None or j["state"] not in ("queued", "claimed"):
                return "DENY"
            if not self.allowed(j["actor"], j["workspace"], "run", t):
                j["state"] = "REVOKED"
                return "REVOKED"
            j["state"] = "claimed"
            hit = self.cache.get((j["workspace"], j["cache_key"])) if j["cache_key"] else None
            return "CACHE_HIT" if hit is not None and self._refs_ok(j["workspace"], [hit]) else "CLAIMED"

    def publish(self, job_id, artifact_id, inputs_used, t):
        inputs = tuple(inputs_used)
        with self._lock:
            j = self.jobs.get(job_id)
            if j is None:
                return "DENY"
            ws = j["workspace"]
            prior = self.artifacts.get(artifact_id)
            if prior is not None and (prior["workspace"] != ws or prior["job"] != job_id):
                return "DENY"
            if not self.allowed(j["actor"], ws, "run", t) or not self._refs_ok(ws, inputs):
                if j["state"] == "claimed":
                    j["state"] = "REFUSED"
                return "DENY"
            if prior is not None:
                return "ALLOW" if j["state"] == "done" and j.get("publication") == (artifact_id, inputs) else "DENY"
            if j["state"] != "claimed":
                return "DENY"
            self.artifacts[artifact_id] = {"workspace": ws, "job": job_id}
            if j["cache_key"]:
                self.cache[(ws, j["cache_key"])] = artifact_id
            self.effects.append(("published", artifact_id, ws))
            j["publication"] = (artifact_id, inputs)
            j["state"] = "done"
            return "ALLOW"

    def download(self, principal, artifact_id, t):
        with self._lock:
            a = self.artifacts.get(artifact_id)
            if a is None or not self.allowed(principal, a["workspace"], "download", t):
                return "DENY"
            self.effects.append(("download", artifact_id, principal))
            return "ALLOW"

    def create_link(self, link_id, principal, artifact_id, t):
        if self.download(principal, artifact_id, t) != "ALLOW":
            return "DENY"
        self.links[link_id] = (principal, artifact_id)
        return "ALLOW"

    def use_link(self, link_id, t):
        principal, artifact_id = self.links[link_id]
        return self.download(principal, artifact_id, t)   # authorized at access, not at creation
