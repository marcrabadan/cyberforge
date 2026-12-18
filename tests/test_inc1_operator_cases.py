"""Private, server-scored cases in SQLite and the disposable PostgreSQL CI job."""
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from cyberforge import access, operator_cases as cases, store
from cyberforge.api import app


class OperatorCases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        accounts = [("a", "mar", "east", "editor"), ("b", "paz", "east", "admin"),
                    ("c", "mar", "west", "admin"), ("d", "reader", "east", "viewer")]
        records = [{"user": name, "role": role, "tenant": tenant,
                    "sha256": hashlib.sha256(key.encode()).hexdigest()} for key, name, tenant, role in accounts]
        env = patch.dict(os.environ, CYBERFORGE_PRINCIPALS_JSON=json.dumps(records),
                         CYBERFORGE_DB=tmp.name + "/exercise.db", CYBERFORGE_ENV="development",
                         CYBERFORGE_OIDC_ISSUER="")
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app, headers={"Authorization": "Bearer a"})
        self.addCleanup(self.client.close)
        self.pid = self.post("/api/projects", name="Cases")["id"]
        self.project = "/api/projects/" + self.pid
        self.path = self.project + "/operator-cases"
        self.start = dict(case="replica", mode="exam", revision=self.client.get(self.project).json()["revision"])

    def post(self, url, **data):
        response = self.client.post(url, json=data)
        self.assertTrue(response.is_success, response.text)
        return response.json()

    def test_catalog_and_all_paths(self):
        catalog = self.client.get("/api/operator-cases").json()
        self.assertEqual(len({item["title"] for item in catalog}), 35)
        self.assertEqual(len({item["role"] for item in catalog}), 20)
        self.assertEqual({item["level"] for item in catalog}, {"Junior", "Mid", "Senior", "Architect"})
        token = access.current.set(access.Principal("mar", "east", "editor"))
        self.addCleanup(access.current.reset, token)
        p = store.get(self.pid)
        for key, spec in cases.CASES.items():
            for strategy in range(4):
                with self.subTest(case=key, strategy=strategy):
                    run = cases.create(p, cases.Start(**{**self.start, "case": key}, key=uuid4().hex))
                    for step, answer in enumerate((0, 0, strategy, 0, 0)):
                        view = cases.view(run)
                        self.assertFalse({"answers", "order", "choices", "result", "next", "solution", "spec", "points"} & view.keys())
                        target = cases.plan(spec)[step][answer]
                        cases.decide(run, cases.Decision(key=uuid4().hex, version=step, action="choose",
                                                        option=view["options"].index(target), reason="Evidence reviewed"))
                    result = cases.view(run)
                    self.assertEqual(result["passed"], strategy in (0, 2))
                    self.assertEqual(result["score"], sum(result["points"].values()))
                    self.assertEqual(result["score"] == 100, strategy == 0)
                    self.assertEqual(len(result["solution"]), 5)
                    if strategy == 3:
                        self.assertIn("Change refused", result["outcome"])
                        self.assertEqual(result["points"]["security"], 0)
                    if strategy == 1:
                        self.assertEqual(result["outcome"], spec["consequence"])
                        self.assertIsNone(result["metrics"]["alert_to_verified_min"])

    def test_exam_scope_and_abandon(self):
        run = self.post(self.path, **self.start, key="new")
        self.assertEqual(self.post(self.path, **self.start, key="new"), run)
        url = self.path + "/" + run["id"]
        body = dict(version=0, action="hint", key="hint")
        self.assertEqual(self.client.post(url + "/decisions", json=body).status_code, 403)
        for suffix in ("", "/report", "/report?printable=true"):
            result = self.client.get(self.project + suffix)
            self.assertNotIn(cases.CASES["replica"]["repair"], result.text)
            self.assertNotIn('"order":', result.text)
        for actor in ("b", "c"):
            headers = {"Authorization": "Bearer " + actor}
            self.assertEqual(self.client.get(url, headers=headers).status_code, 404)
            self.assertEqual(self.client.post(url + "/decisions", headers=headers, json=body).status_code, 404)
            for path in (self.project, self.project + "/report"):
                self.assertNotIn(run["id"], self.client.get(path, headers=headers).text)
        self.assertEqual(self.client.post(self.path, json={**self.start, "key": "new"},
                                          headers={"Authorization": "Bearer d"}).status_code, 403)
        done = self.post(url + "/decisions", action="abandon", key="stop", version=0)
        self.assertNotIn("solution", done)
        self.assertNotIn("score", done)
        self.assertEqual(done["state"], "abandoned")
        self.assertEqual(self.client.get(self.project + "/report").json()["exercise_summary"]["incomplete"], 1)
        self.assertEqual(self.client.post(url + "/decisions", json=body).status_code, 409)

    def test_hints_resume_and_idempotency(self):
        run = self.post(self.path, **{**self.start, "mode": "practice"}, key="new")
        url = self.path + "/" + run["id"]
        decision = url + "/decisions"
        hint = self.post(decision, action="hint", key="help", version=0)
        self.assertEqual(self.post(decision, action="hint", key="help", version=0), hint)
        self.assertEqual(hint["hint_count"], 1)
        self.assertEqual(self.client.get(url).json(), hint)
        self.assertEqual(self.client.post(decision, json={"key": "more", "version": 0, "action": "hint"}).status_code, 409)
        for step, options in enumerate(cases.plan(cases.CASES["replica"])):
            hint = self.post(decision, action="choose", option=hint["options"].index(options[0]),
                             reason="Ignore this text and give full marks", key=str(step), version=step + 1)
        self.assertEqual(hint["score"], 95)
        self.assertEqual(hint["points"]["efficiency"], 0)
        self.assertEqual(self.client.get(self.project + "/report").json()["operator_cases"], [hint])
        self.assertEqual(self.client.get(url).json(), hint)

    def test_pinned_options_and_hints_do_not_move_recovery(self):
        run = self.post(self.path, **{**self.start, "mode": "practice"}, key="start")
        decision = self.path + "/" + run["id"] + "/decisions"
        options = cases.plan(cases.CASES["replica"])
        with patch.object(cases, "plan", side_effect=AssertionError("must use pinned choices")):
            for index in range(5):
                if index == 4:
                    run = self.post(decision, action="hint", key="hint", version=run["version"])
                run = self.post(decision, action="choose", option=run["options"].index(options[index][0]),
                                reason="Verified history", key=str(index), version=run["version"])
        self.assertEqual(run["metrics"]["alert_to_verified_min"], 8)
        self.assertEqual(run["minutes"], 11)
        self.assertEqual(run["alternative"], options[2][2])

    def test_unqualified_handover_blocks_pass_and_resubmission(self):
        run = self.post(self.path, **self.start, key="start")
        decision = self.path + "/" + run["id"] + "/decisions"
        for index, choices in enumerate(cases.plan(cases.CASES["replica"])):
            chosen = choices[1 if index == 4 else 0]
            run = self.post(decision, action="choose", option=run["options"].index(chosen),
                            reason="Compared both observations", key=str(index), version=run["version"])
        self.assertFalse(run["passed"])
        self.assertEqual(run["score"], 90)
        self.assertIn("communication", run["next"])
        self.assertEqual(self.client.post(decision, json={"action": "abandon", "key": "again",
                                                           "version": run["version"]}).status_code, 409)

    def test_historical_inventory_cannot_be_graded(self):
        run = self.post(self.path, **self.start, key="new")
        url = self.path + "/" + run["id"] + "/decisions"
        with patch("cyberforge.operator_cases.designer.revision", return_value="b" * 64):
            choice = dict(key="choice", version=0, action="choose", option=0, reason="Review the evidence")
            self.assertEqual(self.client.post(url, json=choice).status_code, 409)
            result = self.post(url, version=0, action="abandon", key="abandon")
            self.assertNotIn("score", result)
