"""Increment 1, slice 9: change report page 1 and the reproduction command (AC-1.10)."""
import io
import json
import os
import unittest
import uuid
from unittest.mock import patch

from cyberforge import cli
from cyberforge.model import store as M
from cyberforge.twin import authz
from cyberforge.twin import store as T

from test_inc1_changes import OWNER, TWIN_PW, MODEL_PW, asset, principals, rel, token


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class AC_1_10(unittest.TestCase):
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

    @classmethod
    def tearDownClass(cls):
        cls.v2.reset(); cls.env.stop(); cls.admin.close()

    def setUp(self):
        self.ws = "rp" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, self.ws, "t1")
        authz.create_workspace(self.admin, self.ws, "t1")
        for u in ("ann", "ed", "vic"):
            authz.grant(self.admin, u, self.ws, "editor")
        self.v2.service().models.commit(self.ws, [asset("app", "service", 5), asset("db", "database", 4), rel("app", "db")],
                                        author="ann", expected_head=None)

    def call(self, method, path, body=None, user="ann"):
        return self.client.request(method, "/api/v2/workspaces/" + self.ws + path, json=body, headers={"Authorization": "Bearer " + token(user)})

    def send(self, method, url, tok, body=None):
        r = self.client.request(method, url.replace("http://x", ""), json=body, headers={"Authorization": "Bearer " + tok})
        return r.status_code, r.json()

    def validated(self, ops, profile=None, allow_incomplete=False):
        r = self.call("POST", "/changes", {"ops": ops, **({"profile": profile} if profile else {})})
        self.assertEqual(r.status_code, 201, r.text)
        cid = r.json()["id"]
        self.assertEqual(self.call("POST", "/changes/" + cid + "/report").status_code, 405)
        self.assertEqual(self.call("GET", "/changes/" + cid + "/report").status_code, 409)   # not validated yet
        r = self.call("POST", "/changes/" + cid + "/validate", {"sync": True, "allow_incomplete": allow_incomplete})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_page_1_shows_verdict_and_approval_separately_with_fidelity_and_assumptions(self):
        ch = self.validated([asset("cache")])
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve").status_code, 200)
        rep = self.call("GET", "/changes/" + ch["id"] + "/report").json()
        p1 = rep["page1"]
        self.assertEqual((p1["aggregate"], p1["exit_code"]), ("PASS", 0))
        self.assertEqual((p1["approval"]["state"], p1["approval"]["decision"], p1["approval"]["actor"]), ("approved", "approval", "ann"))
        self.assertEqual(set(p1["fidelity"].values()), {"F1"})
        self.assertTrue(p1["assumptions"] and all(a["engine"].startswith("logical@") for a in p1["assumptions"]))
        self.assertEqual((p1["unknowns"], p1["not_evaluated"]), ([], []))
        self.assertEqual(rep["candidate"]["revision_id"], ch["candidate_revision"])
        self.assertEqual(rep["baseline"]["revision_id"], ch["base_revision"])
        self.assertTrue(rep["candidate"]["manifest_id"] and rep["baseline"]["manifest_id"])
        self.assertIn(ch["run"], rep["reproduce"])
        self.assertTrue(rep["engines"])

    def test_not_evaluated_items_and_risk_acceptance_are_on_page_1(self):
        ch = self.validated([asset("fw", "firewall")], profile={"id": "network-change", "version": 1}, allow_incomplete=True)
        r = self.call("POST", "/changes/" + ch["id"] + "/accept-risk",
                      {"checks": ["reachability.declared_flows"], "reason": "F2 not deployed", "expires_at": "2099-01-01T00:00:00+00:00"})
        self.assertEqual(r.status_code, 200, r.text)
        rep = self.call("GET", "/changes/" + ch["id"] + "/report").json()
        self.assertEqual(rep["page1"]["aggregate"], "INCOMPLETE")
        self.assertEqual(rep["page1"]["approval"]["state"], "risk_accepted")
        self.assertIn({"check": "reachability.declared_flows", "reason": "engine not available"}, rep["page1"]["not_evaluated"])
        self.assertIsNone(rep["page1"]["fidelity"]["reachability.declared_flows"])
        self.assertEqual(rep["risk_acceptances"][0]["reason"], "F2 not deployed")

    def test_the_reproduction_command_reproduces_an_identical_body(self):
        ch = self.validated([rel("app", "cache-new"), asset("cache-new")])
        rep = self.call("GET", "/changes/" + ch["id"] + "/report").json()
        self.assertEqual(rep["page1"]["aggregate"], "FAIL")
        out = io.StringIO()
        self.assertEqual(cli.reproduce("http://x", self.ws, ch["run"], token("ann"), send=self.send, out=out), 0)
        printed = json.loads(out.getvalue())
        self.assertTrue(printed["identical"])
        self.assertEqual(printed["body_digest"], rep["body_digest"])
        self.assertNotEqual(printed["reproduction"], ch["run"])
        again = self.call("GET", "/runs/" + printed["reproduction"]).json()
        self.assertEqual(again["envelope"]["cache_hits"], [])   # recomputed, not replayed from the cache
        self.assertEqual(again["envelope"]["reproduction_of"], ch["run"])

    def test_a_reproduction_that_differs_is_reported(self):
        ch = self.validated([asset("cache")])
        from cyberforge.engines import logical
        real = logical.answer
        flipped = lambda check, b, c, budget=None: ({**real(check, b, c, budget), "verdict": "FAIL"} if check == "spof.delta" else real(check, b, c, budget))
        with patch.object(logical, "answer", side_effect=flipped):
            out = io.StringIO()
            self.assertEqual(cli.reproduce("http://x", self.ws, ch["run"], token("ann"), send=self.send, out=out), cli.DIFFERENT)
        self.assertFalse(json.loads(out.getvalue())["identical"])

    def test_a_reproduction_with_a_different_witness_differs(self):
        # Review follow-up: the persisted witness is part of the verdict body, so changed evidence under the same
        # verdict is not "identical".
        ch = self.validated([rel("app", "cache-new"), asset("cache-new")])
        rep = self.call("GET", "/changes/" + ch["id"] + "/report").json()
        failing = [k for k, v in rep["checks"].items() if v["verdict"] == "FAIL"]
        self.assertTrue(failing and all(rep["checks"][k].get("witness") for k in failing))
        from cyberforge.engines import logical
        real = logical.answer
        def other(check, b, c, budget=None):
            r = real(check, b, c, budget)
            return {**r, "witness": "another witness"} if r.get("witness") else r
        with patch.object(logical, "answer", side_effect=other):
            out = io.StringIO()
            self.assertEqual(cli.reproduce("http://x", self.ws, ch["run"], token("ann"), send=self.send, out=out), cli.DIFFERENT)

    def test_viewer_cannot_reproduce(self):
        ch = self.validated([asset("cache")])
        authz.grant(self.admin, "vic", self.ws, "viewer")
        self.assertEqual(self.call("POST", "/runs/" + ch["run"] + "/reproduce", user="vic").status_code, 403)
        self.assertEqual(self.call("GET", "/changes/" + ch["id"] + "/report", user="vic").status_code, 200)


if __name__ == "__main__":
    unittest.main()
