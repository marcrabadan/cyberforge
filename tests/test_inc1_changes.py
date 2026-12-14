"""Increment 1, slice 6: change lifecycle, API v2, CLI, audit, risk acceptance, approval binding and admission
control on PostgreSQL (AC-1.15, 1.16, 1.17, 1.27, 1.28, 1.29, 1.54)."""
import hashlib
import io
import json
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from cyberforge import cli
from cyberforge.model import entities as E
from cyberforge.model import store as M
from cyberforge.twin import authz
from cyberforge.twin import store as T

OWNER, MODEL_APP, MODEL_PW = M.default_dsns()
_, TWIN_APP, TWIN_PW = T.default_dsns()
TOKENS = {"ann": "admin", "ed": "editor", "vic": "viewer"}


def token(user):
    return user + "-token-for-tests-only-0123456789"


def principals(tenant="t1"):
    return [{"user": u, "tenant": tenant, "role": r, "sha256": hashlib.sha256(token(u).encode()).hexdigest()} for u, r in TOKENS.items()] + \
           [{"user": "mallory", "tenant": "t2", "role": "admin", "sha256": hashlib.sha256(token("mallory").encode()).hexdigest()}]


def asset(i, kind="server", crit=3):
    return {"op": "put", "entity": {"kind": "asset", "id": i, "attrs": {"type": kind, "hostname": i, "zone": "z", "criticality": crit}}}


def rel(s, t, kind="depends_on", group=""):
    return {"op": "put", "entity": {"kind": "relationship", "id": E.relationship_id(s, t, kind), "attrs": {"group": group} if group else {}}}


def invariant(service, severity="normal"):
    return {"op": "put", "entity": {"kind": "invariant", "id": "inv-" + service,
                                    "attrs": {"type": "service_survives", "service": service, "failures": "any_single", "severity": severity}}}


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class ChangesApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        M.migrate(OWNER, MODEL_PW)
        T.migrate(OWNER, TWIN_PW)
        cls.admin = T.owner_admin(OWNER)
        cls.env = patch.dict(os.environ, {"CYBERFORGE_PRINCIPALS_JSON": json.dumps(principals()), "CYBERFORGE_ENV": "development",
                                          "CYBERFORGE_OIDC_ISSUER": "", "CYBERFORGE_TOKEN": ""})
        cls.env.start()
        from fastapi.testclient import TestClient
        from cyberforge.api import app
        from cyberforge import api_v2
        cls.v2 = api_v2
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.v2.reset()
        cls.env.stop()
        cls.admin.close()

    def setUp(self):
        self.ws = "ws" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, self.ws, "t1")
        authz.create_workspace(self.admin, self.ws, "t1")
        for u in TOKENS:
            authz.grant(self.admin, u, self.ws, "editor")
        svc = self.v2.service()
        self.base = svc.models.commit(self.ws, [asset("app", "service", 5), asset("db", "database", 4), asset("h1"), asset("h2"),
                                                rel("app", "db"), rel("app", "h1", "runs_on", "hosts"), rel("app", "h2", "runs_on", "hosts")],
                                      author="ann", expected_head=None)["revision"]

    def call(self, method, path, user="ann", body=None):
        h = {"Authorization": "Bearer " + token(user)}
        return self.client.request(method, "/api/v2/workspaces/" + self.ws + path, json=body, headers=h)

    def propose(self, ops, profile=None, user="ann"):
        r = self.call("POST", "/changes", user, {"ops": ops, **({"profile": profile} if profile else {})})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def validated(self, ops, **kw):
        ch = self.propose(ops, **kw)
        r = self.call("POST", "/changes/" + ch["id"] + "/validate", body={"sync": True})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def audit(self, **where):
        with self.v2.service().twin.tx(self.ws) as c:
            rows = c.execute("SELECT actor, action, request_id, tenant, change_set, revision, run FROM twin.audit WHERE workspace=%s ORDER BY seq", (self.ws,)).fetchall()
        keys = ("actor", "action", "request_id", "tenant", "change_set", "revision", "run")
        return [dict(zip(keys, r)) for r in rows if all(dict(zip(keys, r)).get(k) == v for k, v in where.items())]

    # ------------------------------------------------------------------ AC-1.15 / AC-1.16
    def test_ac_1_16_preflight_refuses_without_allow_incomplete_and_enqueues_nothing(self):
        ch = self.propose([asset("fw", "firewall")], profile={"id": "network-change", "version": 1})
        r = self.call("POST", "/changes/" + ch["id"] + "/validate", body={"sync": True})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["detail"]["error"], "profile-not-runnable")
        self.assertEqual([m["capability"] for m in r.json()["detail"]["missing"]], ["reachability.declared_flows"])
        with self.v2.service().twin.tx(self.ws) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM twin.job WHERE workspace=%s", (self.ws,)).fetchone()[0], 0)
        out = io.StringIO()
        self.assertEqual(cli.validate("http://x", self.ws, ch["id"], token("ann"), send=self.send, out=out), cli.NOT_RUNNABLE)

    def send(self, method, url, tok, body=None):
        r = self.client.request(method, url.replace("http://x", ""), json=body, headers={"Authorization": "Bearer " + tok})
        return r.status_code, r.json()

    def test_ac_1_15_allow_incomplete_is_incomplete_and_cli_exits_3(self):
        ch = self.propose([asset("fw", "firewall")], profile={"id": "network-change", "version": 1})
        out = io.StringIO()
        code = cli.validate("http://x", self.ws, ch["id"], token("ann"), allow_incomplete=True, send=self.send, out=out)
        self.assertEqual(code, 3)
        printed = json.loads(out.getvalue())
        self.assertEqual(printed["aggregate"], "INCOMPLETE")
        self.assertEqual(printed["checks"]["reachability.declared_flows"], {"verdict": "NOT_EVALUATED", "reason": "engine not available"})

    def test_cli_exit_codes_follow_the_sealed_verdict(self):
        ok = self.propose([asset("cache")])
        self.assertEqual(cli.validate("http://x", self.ws, ok["id"], token("ann"), send=self.send, out=io.StringIO()), 0)
        bad = self.propose([rel("app", "cache-new"), asset("cache-new")])
        self.assertEqual(cli.validate("http://x", self.ws, bad["id"], token("ann"), send=self.send, out=io.StringIO()), 1)

    # ------------------------------------------------------------------ AC-1.17
    def test_ac_1_17_risk_acceptance_permission_verdict_policy_expiry_and_audit(self):
        # INCOMPLETE through a budget: service.impact cannot finish.
        prop = self.propose([asset("extra")])
        r = self.call("POST", "/changes/" + prop["id"] + "/validate", body={"sync": True, "budget": 1})
        ch = r.json()
        self.assertEqual(ch["verdict"]["aggregate"], "INCOMPLETE")
        future = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        body = {"checks": ["service.impact"], "reason": "maintenance window, manual check done", "expires_at": future}
        r = self.call("POST", "/changes/" + ch["id"] + "/accept-risk", "ed", body)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(self.audit(request_id=r.headers["X-Request-ID"], action="change.accept_risk:denied"))
        r = self.call("POST", "/changes/" + ch["id"] + "/accept-risk", "ann", body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["state"], "risk_accepted")
        self.assertEqual(r.json()["verdict"]["aggregate"], "INCOMPLETE")            # the verdict is unchanged
        rows = self.audit(request_id=r.headers["X-Request-ID"], action="change.risk_acceptance:ok")
        self.assertEqual(rows[0]["run"], ch["run"])
        self.assertEqual(rows[0]["change_set"], ch["id"])
        rep = self.call("GET", "/runs/" + ch["run"]).json()
        self.assertEqual(rep["aggregate"], "INCOMPLETE")
        # Expired acceptances do not count.
        with self.v2.service().twin.tx(self.ws) as c:
            c.execute("INSERT INTO twin.decision(workspace,id,change,kind,binding,actor,role,reason,expires_at) "
                      "SELECT workspace, %s, change, kind, binding, actor, role, reason, now() - interval '1 second' FROM twin.decision "
                      "WHERE workspace=%s AND change=%s", (uuid.uuid4(), self.ws, uuid.UUID(ch["id"])))
        self.assertEqual(self.call("GET", "/changes/" + ch["id"]).json()["state"], "expired")
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/record").status_code, 409)
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/accept-risk", "ann", dict(body, expires_at=past)).status_code, 422)

    def test_ac_1_17_forbidden_for_fail_on_a_critical_invariant(self):
        ch = self.validated([invariant("app", "critical"), rel("app", "solo"), asset("solo")])
        self.assertEqual(ch["verdict"]["aggregate"], "FAIL")
        future = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
        r = self.call("POST", "/changes/" + ch["id"] + "/accept-risk", "ann", {"checks": ["invariants"], "reason": "x", "expires_at": future})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.call("GET", "/changes/" + ch["id"]).json()["state"], "validated")

    # ------------------------------------------------------------------ AC-1.54 / AC-1.28
    def test_ac_1_54_refused_before_seal_and_binding_recorded(self):
        prop = self.propose([asset("extra")])
        self.assertEqual(self.call("POST", "/changes/" + prop["id"] + "/approve").status_code, 409)
        self.call("POST", "/changes/" + prop["id"] + "/validate", body={"sync": False})
        self.assertEqual(self.call("POST", "/changes/" + prop["id"] + "/approve").status_code, 409)   # submitted, not sealed
        from cyberforge.validation import jobs
        svc = self.v2.service()
        jobs.drain(svc.twin, svc.models, self.ws, "w")
        r = self.call("POST", "/changes/" + prop["id"] + "/approve")
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()["decision"]["binding"]
        self.assertEqual(set(b), {"change_set_revision", "base_manifest_id", "candidate_manifest_id", "run_id", "sealed_aggregate",
                                  "profile", "engine_set_digest"})
        self.assertEqual((b["sealed_aggregate"], b["run_id"]), ("PASS", r.json()["run"]))

    def test_ac_1_28_base_moves_after_approval_marks_stale_and_blocks_recording(self):
        ch = self.validated([asset("extra")])
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve").json()["state"], "approved")
        svc = self.v2.service()
        svc.models.commit(self.ws, [asset("other")], author="ann", expected_head=self.base)
        self.assertEqual(self.call("GET", "/changes/" + ch["id"]).json()["state"], "stale")
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/record").status_code, 409)
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve").status_code, 409)

    def test_record_after_approval(self):
        ch = self.validated([asset("extra")])
        self.call("POST", "/changes/" + ch["id"] + "/approve")
        r = self.call("POST", "/changes/" + ch["id"] + "/record")
        self.assertEqual((r.status_code, r.json()["state"]), (200, "recorded"))

    # ------------------------------------------------------------------ AC-1.27
    def test_ac_1_27_audit_rows_and_runtime_role_cannot_rewrite_them(self):
        ch = self.validated([asset("extra")])
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve", "vic").status_code, 403)
        rows = self.audit(change_set=ch["id"])
        actions = [r["action"] for r in rows]
        self.assertIn("change.propose:ok", actions)
        self.assertIn("change.validate:ok", actions)
        self.assertTrue(all(r["tenant"] == "t1" and r["request_id"] for r in rows))
        self.assertEqual([r for r in rows if r["action"] == "change.validate:ok"][0]["run"], ch["run"])
        import psycopg
        with self.v2.service().twin.tx(self.ws) as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute("UPDATE twin.audit SET actor='x' WHERE workspace=%s", (self.ws,))
        with self.v2.service().twin.tx(self.ws) as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute("DELETE FROM twin.audit WHERE workspace=%s", (self.ws,))
        with self.v2.service().twin.tx(self.ws) as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute("DELETE FROM twin.decision WHERE workspace=%s", (self.ws,))

    def test_editor_without_accept_risk_is_denied_and_audited(self):
        ch = self.propose([asset("x")])
        r = self.call("POST", "/changes/" + ch["id"] + "/accept-risk", "ed",
                      {"checks": ["a"], "reason": "r", "expires_at": "2099-01-01T00:00:00+00:00"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.audit(request_id=r.headers["X-Request-ID"])[0]["action"], "change.accept_risk:denied")

    def test_other_tenant_sees_no_workspace(self):
        self.assertEqual(self.call("GET", "/changes/" + str(uuid.uuid4()), "mallory").status_code, 404)

    # ------------------------------------------------------------------ AC-1.29
    def test_ac_1_29_admission_limits_before_commit(self):
        many = [asset("n%05d" % i) for i in range(E.MAX_OPS + 1)]
        r = self.call("POST", "/changes", body={"ops": many})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["detail"]["errors"][0]["limit"], "MAX_OPS")
        big = asset("big")
        big["entity"]["provenance"] = {"blob": "x" * (E.MAX_ENTITY_BYTES + 1)}
        r = self.call("POST", "/changes", body={"ops": [big]})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()["detail"]["errors"][0]["limit"], "MAX_ENTITY_BYTES")
        svc = self.v2.service()
        self.assertEqual(svc.models.head(self.ws), self.base)
        with svc.models.tx(self.ws) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM model.change_set WHERE workspace=%s", (self.ws,)).fetchone()[0], 1)

    # ------------------------------------------------------------------ PR 20 review follow-ups
    def test_workspace_grants_are_enforced_on_every_change_route(self):
        ch = self.validated([asset("extra")])
        authz.revoke(self.admin, "ed", self.ws)
        self.assertEqual(self.call("GET", "/changes/" + ch["id"], "ed").status_code, 404)
        self.assertEqual(self.call("POST", "/changes", "ed", {"ops": [asset("y")]}).status_code, 404)
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve", "ed").status_code, 404)
        authz.grant(self.admin, "ed", self.ws, "viewer")
        self.assertEqual(self.call("GET", "/changes/" + ch["id"], "ed").status_code, 200)
        r = self.call("POST", "/changes/" + ch["id"] + "/approve", "ed")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.audit(request_id=r.headers["X-Request-ID"])[0]["action"], "change.approve:denied")
        self.assertEqual(self.call("POST", "/changes", "ed", {"ops": [asset("y")]}).status_code, 403)

    def test_viewer_denials_are_audited(self):
        ch = self.validated([asset("extra")])
        for path, action in (("/approve", "change.approve"), ("/record", "change.record"), ("/validate", "change.validate")):
            r = self.call("POST", "/changes/" + ch["id"] + path, "vic", {})
            self.assertEqual(r.status_code, 403, path)
            self.assertEqual(self.audit(request_id=r.headers["X-Request-ID"])[0]["action"], action + ":denied")
        r = self.call("POST", "/changes", "vic", {"ops": [asset("y")]})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.audit(request_id=r.headers["X-Request-ID"])[0]["action"], "change.propose:denied")

    def test_malformed_expiry_is_a_validation_error(self):
        ch = self.propose([asset("fw", "firewall")], profile={"id": "network-change", "version": 1})
        self.call("POST", "/changes/" + ch["id"] + "/validate", body={"sync": True, "allow_incomplete": True})
        for bad in ("not-a-date", "2099-01-01T00:00:00"):
            r = self.call("POST", "/changes/" + ch["id"] + "/accept-risk", "ann", {"checks": ["a"], "reason": "r", "expires_at": bad})
            self.assertEqual(r.status_code, 422, (bad, r.text))

    def test_record_is_serialized_with_branch_updates(self):
        import threading
        ch = self.validated([asset("extra")])
        self.call("POST", "/changes/" + ch["id"] + "/approve")
        svc = self.v2.service()
        original, mover = svc.binding, {}

        def binding(ws, row):
            b = original(ws, row)
            if "thread" not in mover:
                t = threading.Thread(target=lambda: svc.models.commit(self.ws, [asset("other")], author="ann", expected_head=self.base))
                mover["thread"] = t
                t.start()
                t.join(1.0)
                mover["moved_before_write"] = not t.is_alive()
            return b

        with patch.object(svc, "binding", side_effect=binding):
            r = self.call("POST", "/changes/" + ch["id"] + "/record")
        mover["thread"].join(10)
        if r.status_code == 200:
            self.assertFalse(mover["moved_before_write"], "the base moved after the freshness check and the change was still recorded")
        else:
            self.assertEqual(r.status_code, 409)
        self.assertEqual(svc.models.head(self.ws) != self.base, True)


if __name__ == "__main__":
    unittest.main()
