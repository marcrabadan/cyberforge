"""Track O-1: tenant isolation (AC-O.1).

Cross-tenant matrix: two tenants x {admin, editor, viewer, project-restricted, deprovisioned} x every /api/v2 route,
plus every job type (validation and ingest runs) on the worker path; and runtime queries without a workspace setting
return zero rows from every table the runtime roles can read.

In the versioned model the workspace is the project: "project-restricted" is a principal of the right tenant with no
grant on the workspace. "Deprovisioned" is an identity the provisioning check refuses.
"""
import hashlib
import json
import os
import unittest
import uuid
from unittest.mock import patch

from cyberforge.model import store as M
from cyberforge.twin import authz
from cyberforge.twin import store as T
from cyberforge.twin import worker as W

OWNER, MODEL_APP, MODEL_PW = M.default_dsns()
_, TWIN_APP, TWIN_PW = T.default_dsns()

# user: (tenant, global role, grant on workspace A or None)
PERSONAS = {
    "a1": ("t1", "admin", "editor"), "e1": ("t1", "editor", "editor"), "v1": ("t1", "viewer", "viewer"),
    "r1": ("t1", "editor", None), "d1": ("t1", "editor", "editor"),
    # The t2 admin even holds a grant row on t1's workspace: the tenant check must refuse it on its own.
    "a2": ("t2", "admin", "editor"), "e2": ("t2", "editor", None), "v2": ("t2", "viewer", None),
    "r2": ("t2", "editor", None), "d2": ("t2", "editor", None),
}
DEPROVISIONED = {"d1", "d2"}


def token(user):
    return user + "-o1-token-for-tests-only-0123456789"


def principals():
    return [{"user": u, "tenant": t, "role": r, "sha256": hashlib.sha256(token(u).encode()).hexdigest()}
            for u, (t, r, _) in PERSONAS.items()]


def asset(i):
    return {"op": "put", "entity": {"kind": "asset", "id": i, "attrs": {"type": "server", "hostname": i, "zone": "z", "criticality": 3}}}


ROUTES = [  # (method, path template, body, mutating)
    ("POST", "/changes", {"ops": [asset("x")]}, True),
    ("GET", "/changes/{cid}", None, False),
    ("POST", "/changes/{cid}/validate", {"sync": True}, True),
    ("POST", "/changes/{cid}/approve", None, True),
    ("POST", "/changes/{cid}/accept-risk", {"checks": ["a"], "reason": "r", "expires_at": "2099-01-01T00:00:00+00:00"}, True),
    ("POST", "/changes/{cid}/record", None, True),
    ("GET", "/runs/{run}", None, False),
    ("GET", "/changes/{cid}/report", None, False),
    ("POST", "/runs/{run}/reproduce", None, True),
    ("GET", "/revisions/{rev}/export", None, False),
    ("GET", "/diff?base={rev}&candidate={rev}", None, False),
    ("GET", "/revisions/{rev}/exposure?fixed_version=1", None, False),
]


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class TenantIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        M.migrate(OWNER, MODEL_PW)
        T.migrate(OWNER, TWIN_PW)
        cls.admin = T.owner_admin(OWNER)
        cls.env = patch.dict(os.environ, {"CYBERFORGE_PRINCIPALS_JSON": json.dumps(principals()), "CYBERFORGE_ENV": "development",
                                          "CYBERFORGE_OIDC_ISSUER": "", "CYBERFORGE_TOKEN": ""})
        cls.env.start()
        from fastapi.testclient import TestClient
        from cyberforge import api_v2
        from cyberforge.api import app
        cls.v2, cls.client = api_v2, TestClient(app)
        cls.provisioned = patch("cyberforge.provisioning.allowed", side_effect=lambda tenant, user: user not in DEPROVISIONED)
        cls.provisioned.start()

    @classmethod
    def tearDownClass(cls):
        cls.provisioned.stop()
        cls.v2.reset()
        cls.env.stop()
        cls.admin.close()

    def workspace(self, tenant, grants):
        ws = "o1" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, ws, tenant)
        authz.create_workspace(self.admin, ws, tenant)
        for user, role in grants.items():
            authz.grant(self.admin, user, ws, role)
        svc = self.v2.service()
        svc.models.commit(ws, [asset("app"), asset("db")], author="seed", expected_head=None)
        return ws

    def setUp(self):
        self.a = self.workspace("t1", {u: g for u, (_, _, g) in PERSONAS.items() if g})
        self.b = self.workspace("t2", {"e2": "editor"})

    def call(self, user, method, ws, path, body=None):
        return self.client.request(method, "/api/v2/workspaces/" + ws + path, json=body, headers={"Authorization": "Bearer " + token(user)})

    def change(self, ws, user):
        r = self.call(user, "POST", ws, "/changes", {"ops": [asset("seeded-" + uuid.uuid4().hex[:6])]})
        self.assertEqual(r.status_code, 201, r.text)
        cid = r.json()["id"]
        r = self.call(user, "POST", ws, "/changes/" + cid + "/validate", {"sync": True})
        self.assertEqual(r.status_code, 200, r.text)
        return cid, r.json()["run"]

    def audit_count(self, ws):
        return self.admin.execute("SELECT count(*) FROM twin.audit WHERE workspace=%s", (ws,)).fetchone()[0]

    # ------------------------------------------------------------------ routes
    def test_every_v2_route_is_in_the_matrix(self):
        served = sorted((m, r.path.replace("/api/v2/workspaces/{ws}", "")) for r in self.v2.router.routes for m in r.methods)
        covered = sorted((m, p.split("?")[0].replace("{rev}", "{rid}") if "/revisions/" in p else p.split("?")[0]) for m, p, _, _ in ROUTES)
        self.assertEqual(served, covered)

    def test_ac_o_1_cross_tenant_matrix(self):
        cid, run = self.change(self.a, "a1")
        rev = self.v2.service().models.head(self.a)
        missing = self.call("e2", "GET", "o1" + uuid.uuid4().hex[:10], "/changes/" + cid)
        self.assertEqual(missing.status_code, 404)
        for user, (tenant, role, grant) in sorted(PERSONAS.items()):
            for method, template, body, mutating in ROUTES:
                path = template.format(cid=cid, run=run, rev=rev)
                before = self.audit_count(self.a)
                r = self.call(user, method, self.a, path, body)
                where = (user, method, template)
                if user in DEPROVISIONED:
                    self.assertEqual(r.status_code, 403, where)
                    self.assertEqual(self.audit_count(self.a), before, where)
                elif tenant != "t1" or grant is None:
                    # Another tenant, or no grant: indistinguishable from a workspace that does not exist, and no trace.
                    self.assertEqual((r.status_code, r.json()), (404, missing.json()), where)
                    self.assertEqual(self.audit_count(self.a), before, where)
                elif grant == "viewer" or role == "viewer" or (template.endswith("accept-risk") and role != "admin"):
                    # Read-only callers, and editors for the admin-only risk acceptance: refused per action.
                    if mutating:
                        self.assertEqual(r.status_code, 403, where)
                        self.assertEqual(self.audit_count(self.a), before + 1, where)   # the denial is audited
                    else:
                        self.assertEqual(r.status_code, 200, where)
                else:
                    self.assertNotIn(r.status_code, (401, 403, 404), (where, r.text))
        # The positive control on the other side: t2's own editor works in t2's workspace, and t1 cannot see it.
        cid_b, run_b = self.change(self.b, "e2")
        self.assertEqual(self.call("e2", "GET", self.b, "/runs/" + run_b).status_code, 200)
        for user in ("a1", "e1", "v1"):
            self.assertEqual(self.call(user, "GET", self.b, "/changes/" + cid_b).status_code, 404, user)
            self.assertEqual(self.call(user, "GET", self.b, "/runs/" + run_b).status_code, 404, user)

    def test_a_revoked_or_deleted_workspace_answers_like_a_missing_one(self):
        cid, _ = self.change(self.a, "e1")
        authz.revoke(self.admin, "e1", self.a)
        self.assertEqual(self.call("e1", "GET", self.a, "/changes/" + cid).status_code, 404)
        self.admin.execute("UPDATE twin.workspace SET deleted=true WHERE id=%s", (self.a,))
        self.assertEqual(self.call("a1", "GET", self.a, "/changes/" + cid).status_code, 404)

    # ------------------------------------------------------------------ job types
    def test_ac_o_1_jobs_of_one_workspace_are_never_claimed_through_another(self):
        from cyberforge.validation import jobs
        svc = self.v2.service()
        head_a = svc.models.head(self.a)
        run_a = jobs.submit(svc.twin, svc.models, self.a, "e1", head_a, baseline=head_a)
        ingest_a = W.create_run(svc.twin, self.a, "e1", [{"id": "parse", "gating": True, "questions": ["parse"]}], {"parse": {"configs": []}})
        head_b = svc.models.head(self.b)
        run_b = jobs.submit(svc.twin, svc.models, self.b, "e2", head_b, baseline=head_b)
        # Bound to B, a worker sees neither A's validation nor A's ingest jobs, even when it names A's runs.
        self.assertIsNone(W.claim(svc.twin, self.b, "w-b", run=run_a))
        self.assertIsNone(W.claim(svc.twin, self.b, "w-b", run=ingest_a))
        jobs.drain(svc.twin, svc.models, self.b, "w-b")
        self.assertIn("aggregate", jobs.report(svc.twin, self.b, run_b))
        with svc.twin.tx(self.b) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM twin.job WHERE workspace=%s", (self.a,)).fetchone()[0], 0)
        states = self.admin.execute("SELECT state FROM twin.job WHERE workspace=%s", (self.a,)).fetchall()
        self.assertTrue(states and all(s == "QUEUED" for (s,) in states), states)
        with self.assertRaises(T.NotFound):
            jobs.report(svc.twin, self.b, run_a)

    # ------------------------------------------------------------------ no tenant setting, zero rows
    def test_ac_o_1_runtime_roles_see_zero_rows_without_a_workspace_setting(self):
        import psycopg
        self.change(self.a, "a1")
        for dsn, schema in ((TWIN_APP, "twin"), (MODEL_APP, "model")):
            with psycopg.connect(dsn) as c:
                tables = [t for (t,) in c.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema=%s AND table_type='BASE TABLE' "
                    "AND has_table_privilege(current_user, table_schema||'.'||table_name, 'SELECT') ORDER BY 1", (schema,))]
                self.assertTrue(tables, schema)
                populated = 0
                for t in tables:
                    populated += self.admin.execute(f"SELECT count(*) FROM {schema}.{t}").fetchone()[0] > 0
                    self.assertEqual(c.execute(f"SELECT count(*) FROM {schema}.{t}").fetchone()[0], 0, schema + "." + t)
                    # Bound to B, nothing of A is visible either.
                    c.execute("SELECT set_config('cf.workspace', %s, false)", (self.b,))
                    col = "id" if t == "workspace" else "workspace"
                    self.assertEqual(c.execute(f"SELECT count(*) FROM {schema}.{t} WHERE {col}=%s", (self.a,)).fetchone()[0], 0, schema + "." + t)
                    c.execute("RESET cf.workspace")
                self.assertGreater(populated, 3, schema)

    def test_ac_o_1_writes_for_another_workspace_are_refused(self):
        import psycopg
        with psycopg.connect(TWIN_APP) as c:
            c.execute("SELECT set_config('cf.workspace', %s, false)", (self.b,))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute("INSERT INTO twin.event_log(workspace, run, what) VALUES (%s, %s, 'x')", (self.a, uuid.uuid4()))


if __name__ == "__main__":
    unittest.main()
