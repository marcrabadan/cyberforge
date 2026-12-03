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
ROLE_ACTIONS = {"reader": {"read", "download"}, "editor": {"read", "download", "run"},
                "approver": {"read", "download", "approve"}}


class World:
    def __init__(self, workspaces, grants):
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
        self.revoked[(principal, ws)] = t

    def _refs_ok(self, ws, refs):
        return all(self.artifacts.get(r, {}).get("workspace") == ws for r in refs)

    def enqueue(self, job_id, actor, ws, refs, t, cache_key=None):
        if not self.allowed(actor, ws, "run", t) or not self._refs_ok(ws, refs):
            return "DENY"
        self.jobs[job_id] = {"actor": actor, "workspace": ws, "tenant": self.ws_tenant[ws], "refs": list(refs),
                             "state": "queued", "cache_key": cache_key}
        return "ALLOW"

    def claim(self, job_id, t):
        j = self.jobs.get(job_id)
        if j is None:
            return "DENY"
        if not self.allowed(j["actor"], j["workspace"], "run", t):
            j["state"] = "REVOKED"
            return "REVOKED"
        j["state"] = "claimed"
        hit = self.cache.get((j["workspace"], j["cache_key"])) if j["cache_key"] else None
        return "CACHE_HIT" if hit else "CLAIMED"

    def publish(self, job_id, artifact_id, inputs_used, t):
        j = self.jobs.get(job_id)
        if j is None:
            return "DENY"
        prior = self.artifacts.get(artifact_id)
        if prior is not None and prior["job"] != job_id:
            return "DENY"            # Project Phase 3.2: an artifact ID is bound to one job and workspace
        if j["state"] != "claimed" or not self.allowed(j["actor"], j["workspace"], "run", t) \
                or not self._refs_ok(j["workspace"], inputs_used):
            j["state"] = "REFUSED" if j["state"] == "claimed" else j["state"]
            return "DENY"
        self.artifacts[artifact_id] = {"workspace": j["workspace"], "job": job_id}
        if j["cache_key"]:
            self.cache[(j["workspace"], j["cache_key"])] = artifact_id
        self.effects.append(("published", artifact_id, j["workspace"]))
        j["state"] = "done"
        return "ALLOW"

    def download(self, principal, artifact_id, t):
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
