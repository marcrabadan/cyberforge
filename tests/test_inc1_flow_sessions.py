"""Exercise the same project endpoints against SQLite and the CI PostgreSQL service."""
import hashlib
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from cyberforge import store
from cyberforge.api import app
from cyberforge.model.canon import canon
from cyberforge.temporal.flow import Flow


class FlowSessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        actors = [("a", "mar", "east", "editor"), ("b", "paz", "east", "admin"),
                  ("c", "mar", "west", "admin"), ("d", "reader", "east", "viewer")]
        records = [{"user": name, "role": role, "tenant": tenant,
                    "sha256": hashlib.sha256(key.encode()).hexdigest()} for key, name, tenant, role in actors]
        env = patch.dict(os.environ, CYBERFORGE_PRINCIPALS_JSON=json.dumps(records),
                         CYBERFORGE_DB=tmp.name + "/exercise.db", CYBERFORGE_ENV="development",
                         CYBERFORGE_OIDC_ISSUER="")
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app, headers={"Authorization": "Bearer a"})
        self.addCleanup(self.client.close)
        self.pid = self.post("/api/projects", name="Flow test")["id"]
        self.base = "/api/projects/" + self.pid
        self.path = self.base + "/flows"
        self.revision = self.client.get(self.base).json()["revision"]

    def post(self, url, **data):
        response = self.client.post(url, json=data)
        self.assertTrue(response.is_success, response.text)
        return response.json()

    def inputs(self, **kw):
        return {"revision": self.revision, "reason": "Private test rationale", "key": uuid4().hex, **kw}

    def start(self, **kw):
        return self.post(self.path, **self.inputs(**kw))

    def url(self, run):
        return self.path + "/" + run["id"]

    def act(self, run, action, **kw):
        return self.post(self.url(run) + "/decisions", **self.inputs(action=action, version=run["version"], **kw))

    def test_causal_replay_restore_and_branch(self):
        run = self.start(seed=2, delay=4, duration=12)
        self.assertEqual(run["pending"][0]["t"], 4)
        for _ in range(7):
            run = self.act(run, "step")
        self.assertEqual(run["services"]["checkout"], "DOWN")
        self.assertEqual(run["services"]["postgres"], "UP")
        full = self.act(run, "finish")
        log = full["log"]
        self.assertEqual([e["kind"] for e in log], [
            "schedule", "block", "connection_failed", "waiting", "retry", "pool_exhausted",
            "service_error", "alert", "restore_flow", "reconnected", "drain", "drain", "drain",
            "drain", "recovered"])
        self.assertEqual(log[8]["t"] - log[1]["t"], 12)
        self.assertEqual([e["cause"] for e in log], [None, 1, 2, 3, 4, 5, 6, 7, 2, 9, 10, 11, 12, 13, 14])
        self.assertEqual(log[-2]["metrics"]["waiting"], 0)
        self.assertTrue(log[-2]["metrics"]["alert"])
        self.assertFalse(full["metrics"]["alert"])
        self.assertEqual(full["aggregate"], "COMPLETE")
        self.assertEqual(self.client.get(self.url(full) + "/replay").json()["log_digest"], full["log_digest"])
        fork = self.act(full, "branch", checkpoint=2)
        same = self.act(fork, "finish")
        self.assertEqual(canon(same["log"]), canon(log))
        self.assertEqual(same["intervals"], full["intervals"])
        other = self.act(full, "branch", checkpoint=2)
        early = self.act(self.act(other, "restore"), "finish")
        self.assertEqual(early["metrics"]["errors"], 0)
        diff = self.client.get(self.url(full) + "/compare/" + early["id"]).json()
        self.assertFalse(diff["identical"])
        self.assertEqual(diff["shared_events"], 3)
        self.assertEqual(self.client.get(self.url(full)).json(), full)
        self.assertEqual(self.client.get(self.url(early) + "/replay").json()["identical"], True)

    def test_concurrent_retry_audited_once_and_stale_version_refused(self):
        req = self.inputs()
        run = self.post(self.path, **req)
        self.assertEqual(self.post(self.path, **req), run)
        body = self.inputs(action="step", version=0)
        url = self.url(run) + "/decisions"
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda _: self.post(url, **body), range(4)))
        self.assertTrue(all(r == responses[0] for r in responses))
        self.assertEqual(responses[0]["version"], 1)
        self.assertEqual(len([e for e in store.get(self.pid)["audit"] if "/flows" in e["operation"]]), 2)
        for change in ({"action": "cancel"}, {"key": "other"}):
            self.assertEqual(self.client.post(url, json={**body, **change}).status_code, 409)

    def test_interruption_rolls_back_then_retry_and_cancel_remain_incomplete(self):
        run = self.start()
        decide = Flow.decide

        def interrupt(kernel, action):
            decide(kernel, action)
            raise RuntimeError("interrupted")

        with patch.object(Flow, "decide", interrupt), self.assertRaises(RuntimeError):
            self.act(run, "finish", key="same")
        self.assertEqual(self.client.get(self.url(run)).json(), run)
        self.assertEqual(self.act(run, "finish", key="same")["aggregate"], "COMPLETE")
        cancelled = self.act(self.start(), "cancel")
        self.assertEqual(cancelled["pending"], [])
        self.assertEqual(cancelled["aggregate"], "INCOMPLETE")
        self.assertTrue(self.client.get(self.url(cancelled) + "/replay").json()["identical"])
        url = self.url(cancelled) + "/decisions"
        self.assertEqual(self.client.post(url, json=self.inputs(action="step", version=1)).status_code, 409)
        limited = self.act(self.start(max_events=3), "finish")
        self.assertEqual(limited["coverage"]["events_processed"], 3)
        self.assertEqual(limited["state"], "incomplete")
        self.start()
        report = self.client.get(self.base + "/report").json()
        self.assertEqual(report["exercise_summary"]["incomplete"], 3)
        self.assertEqual(report["exercise_summary"]["completed"], 1)

    def test_project_revision_unknown_relationship_and_version_pins(self):
        before = self.start()
        csv = "asset_id,type,hostname,zone,criticality\na,application,A,x,4\nb,database,B,y,5\nf,firewall,F,z,4\n"
        self.revision = self.post(self.base + "/assets/import", text=csv, commit=True)["revision"]
        for rev in (before["spec"]["revision"], self.revision):
            result = self.client.post(self.url(before) + "/decisions", json=self.inputs(
                revision=rev, action="step", version=0))
            self.assertEqual(result.status_code, 409)
        selection = {"app": "a", "database": "b", "firewall": "f"}
        unknown = self.start(selection=selection)
        self.assertEqual(unknown["services"]["a"], "UNKNOWN")
        self.assertIsNone(unknown["metrics"]["errors"])
        self.assertEqual(unknown["state"], "incomplete")
        self.assertIn("dependency", unknown["coverage"]["reason"])
        self.revision = self.post(self.base + "/relationships/import", commit=True, revision=self.revision,
                                  text="source_id,target_id,relation_type\na,b,depends_on\n")["revision"]
        known = self.start(selection=selection)
        self.assertEqual(known["spec"]["source"], "project")
        self.assertEqual(self.act(known, "finish")["services"]["a"], "UP")
        with patch("cyberforge.temporal.flow.VERSION", "future"):
            self.assertEqual(self.client.get(self.url(known) + "/replay").status_code, 409)
        self.assertEqual(self.client.get(self.url(before) + "/compare/" + known["id"]).status_code, 409)

    def test_checkpoint_integrity_and_branch_retry(self):
        run = self.start()
        source = self.act(run, "step")
        branch = self.act(source, "branch", checkpoint=1, key="restore-once")
        self.assertEqual(self.act(source, "branch", checkpoint=1, key="restore-once"), branch)
        self.assertEqual(len(self.client.get(self.path).json()), 2)
        store.change(self.pid, lambda p: p["flow_runs"][1]["checkpoint"]["overlay"]["metrics"].update(errors=99))
        self.assertEqual(self.client.get(self.url(branch) + "/replay").status_code, 409)
        self.assertEqual(self.client.post(self.url(branch) + "/decisions",
                                          json=self.inputs(action="step", version=1)).status_code, 409)
        self.assertTrue(self.client.get(self.url(source) + "/replay").json()["identical"])

    def test_step_and_finish_match_at_every_active_checkpoint(self):
        reference = self.act(self.start(seed=14), "finish")
        run = self.start(seed=14)
        while run["state"] == "running":
            fork = self.act(run, "branch", checkpoint=run["version"])
            finished = self.act(fork, "finish")
            self.assertEqual(reference["log_digest"], finished["log_digest"])
            run = self.act(run, "step")
        self.assertEqual(run["log_digest"], reference["log_digest"])
        self.assertEqual(run["log"][-1]["kind"], "recovered")

    def test_private_even_from_other_project_admin_and_same_subject_in_other_tenant(self):
        run = self.start()
        other = self.post("/api/projects", name="Second")
        self.assertEqual(self.client.get("/api/projects/" + other["id"] + "/flows/" + run["id"]).status_code, 404)
        self.assertNotIn("flow_runs", self.client.get(self.base).json())
        for key in ("b", "c"):
            headers = {"Authorization": "Bearer " + key}
            for suffix in ("", "/replay", "/compare/" + run["id"]):
                self.assertEqual(self.client.get(self.url(run) + suffix, headers=headers).status_code, 404)
            self.assertEqual(self.client.post(self.url(run) + "/decisions", headers=headers,
                                              json=self.inputs(action="branch", checkpoint=0, version=0)).status_code, 404)
            for url in (self.base, self.path, self.base + "/report", self.base + "/report?printable=true"):
                response = self.client.get(url, headers=headers)
                self.assertNotIn("Private test rationale", response.text)
                self.assertNotIn(run["id"], response.text)
        self.assertEqual(self.client.post(self.path, headers={"Authorization": "Bearer d"},
                                          json=self.inputs()).status_code, 403)
        self.assertEqual(self.client.post(self.path, json=self.inputs(participant="b")).status_code, 422)
        self.assertEqual(self.client.post(self.path, json=self.inputs(reason="  ")).status_code, 422)
