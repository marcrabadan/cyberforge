"""Increment 1, slice 8: retention and pinned storage on the model store (AC-1.25, AC-1.53)."""
import os
import threading
import unittest
import uuid
from unittest.mock import patch

from cyberforge.model import retention as R
from cyberforge.model import store as M
from cyberforge.twin import authz
from cyberforge.twin import store as T

OWNER, MODEL_APP, MODEL_PW = M.default_dsns()
_, TWIN_APP, TWIN_PW = T.default_dsns()


def asset(i, **attrs):
    return {"op": "put", "entity": {"kind": "asset", "id": i, "attrs": {"type": "server", "hostname": i, "zone": "z", "criticality": 3, **attrs}}}


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class Retention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        M.migrate(OWNER, MODEL_PW)
        T.migrate(OWNER, TWIN_PW)
        cls.admin = T.owner_admin(OWNER)
        cls.models = M.ModelStore(MODEL_APP)
        cls.twin = T.Twin(TWIN_APP)

    @classmethod
    def tearDownClass(cls):
        cls.models.close(); cls.twin.close(); cls.admin.close()

    def ws(self, tenant="t1"):
        w = "rt" + uuid.uuid4().hex[:10]
        M.create_workspace(OWNER, w, tenant)
        authz.create_workspace(self.admin, w, tenant)
        authz.grant(self.admin, "ed", w, "editor")
        return w

    def counts(self, w):
        return {t: self.admin.execute(f"SELECT count(*) FROM model.{t} WHERE workspace=%s", (w,)).fetchone()[0]
                for t in ("revision", "manifest", "manifest_page", "entity_version")}

    def dangling(self, w):
        """Page entries without their entity version, and manifest pages that are missing: must always be empty."""
        missing = self.admin.execute(
            "SELECT p.digest, e.value FROM model.manifest_page p, jsonb_each_text(p.entries) e WHERE p.workspace=%s "
            "AND NOT EXISTS (SELECT 1 FROM model.entity_version v WHERE v.workspace=p.workspace AND v.digest=e.value)", (w,)).fetchall()
        missing += self.admin.execute(
            "SELECT m.id, e.value FROM model.manifest m, jsonb_each_text(m.pages) e WHERE m.workspace=%s "
            "AND NOT EXISTS (SELECT 1 FROM model.manifest_page p WHERE p.workspace=m.workspace AND p.digest=e.value)", (w,)).fetchall()
        return missing

    def estate(self):
        w = self.ws()
        base = self.models.commit(w, [asset("a"), asset("b")], author="ed", expected_head=None)["revision"]
        self.models.fork(w, "scratch", base)
        scratch = self.models.commit(w, [asset("only-scratch", owner="x")], author="ed", expected_head=base, branch="scratch")["revision"]
        self.models.fork(w, "pinned", base)
        pinned = self.models.commit(w, [asset("pinned-x")], author="ed", expected_head=base, branch="pinned")["revision"]
        from cyberforge.validation import jobs
        run = jobs.submit(self.twin, self.models, w, "ed", pinned, baseline=base)
        R.retire_branch(self.admin, w, "scratch")
        R.retire_branch(self.admin, w, "pinned")
        return w, base, scratch, pinned, run

    # ------------------------------------------------------------------ AC-1.25
    def test_ac_1_25_prune_removes_only_unreferenced_content(self):
        w, base, scratch, pinned, _ = self.estate()
        report = R.plan(self.admin, w)
        self.assertEqual(report["revisions"], [scratch])
        dead_manifest = self.models.revision(w, scratch)["manifest_id"]
        self.assertEqual(report["manifests"], [dead_manifest])
        self.assertEqual(len(report["entity_versions"]), 1)   # only the scratch-only asset
        with patch.dict(os.environ, {R.GATE: "1"}):
            R.sweep(self.admin, w)
        with self.assertRaises(M.NotFound):
            self.models.revision(w, scratch)
        # A manifest a run references survives the prune, with its content, and so does the base.
        self.assertEqual(set(self.models.read(w, pinned)), {"asset:a", "asset:b", "asset:pinned-x"})
        self.assertEqual(set(self.models.read(w, base)), {"asset:a", "asset:b"})
        self.assertEqual(self.dangling(w), [])
        self.assertEqual(R.plan(self.admin, w)["revisions"], [])

    def test_ac_1_25_change_and_change_set_pins(self):
        w = self.ws()
        base = self.models.commit(w, [asset("a")], author="ed", expected_head=None)["revision"]
        self.models.fork(w, "change/x", base)
        cand = self.models.commit(w, [asset("c")], author="ed", expected_head=base, branch="change/x")["revision"]
        with self.twin.tx(w) as c:
            c.execute("INSERT INTO twin.change(workspace,id,branch,base_branch,base_revision,candidate_revision,profile,state,author) "
                      "VALUES (%s,%s,'change/x','main',%s,%s,'[\"service-change\",1]'::jsonb,'recorded','ed')", (w, uuid.uuid4(), base, cand))
        R.retire_branch(self.admin, w, "change/x")
        self.assertEqual(R.plan(self.admin, w)["revisions"], [])   # the recorded change pins its candidate
        with self.assertRaises(ValueError):
            R.retire_branch(self.admin, w, "main")

    # ------------------------------------------------------------------ AC-1.53
    def test_ac_1_53_destructive_collection_is_off_by_default(self):
        w, *_ = self.estate()
        before = self.counts(w)
        with patch.dict(os.environ, {R.GATE: ""}):
            with self.assertRaises(R.SweepDisabled):
                R.sweep(self.admin, w)
        self.assertEqual(self.counts(w), before)
        self.assertTrue(R.plan(self.admin, w)["entity_versions"])

    def test_ac_1_53_a_binder_deduplicating_onto_collectable_content_keeps_it(self):
        # The scratch-only entity version is collectable; a commit on main re-adds the identical entity and so
        # deduplicates onto it. The sweep starts while that commit is in flight (after its content is written).
        w, base, *_ = self.estate()
        swept = {}

        def run_sweep():
            with patch.dict(os.environ, {R.GATE: "1"}):
                a = T.owner_admin(OWNER)
                try:
                    swept["report"] = R.sweep(a, w)
                finally:
                    a.close()

        def in_flight(point):
            if point == "after-content":
                t = threading.Thread(target=run_sweep)
                swept["thread"] = t
                t.start()
                t.join(1.0)
                swept["finished_during_commit"] = not t.is_alive()

        r = self.models.commit(w, [asset("only-scratch", owner="x")], author="ed", expected_head=base, crash=in_flight)
        swept["thread"].join(10)
        self.assertFalse(swept["finished_during_commit"], "the sweep ran while a binder held collectable content")
        self.assertIn("asset:only-scratch", self.models.read(w, r["revision"]))
        self.assertEqual(self.dangling(w), [])

    def test_ac_1_53_concurrent_binders_and_collector_leave_every_pinned_object_readable(self):
        w, base, *_ = self.estate()
        heads, errors = [base], []

        def binder():
            try:
                for i in range(15):
                    r = self.models.commit(w, [asset("only-scratch", owner="x"), asset("n%d" % i)], author="ed", expected_head=heads[-1])
                    heads.append(r["revision"])
                    self.models.fork(w, "tmp%d" % i, r["revision"])
            except Exception as e:   # pragma: no cover - reported below
                errors.append(e)

        def collector():
            a = T.owner_admin(OWNER)
            try:
                with patch.dict(os.environ, {R.GATE: "1"}):
                    for i in range(15):
                        try:
                            R.retire_branch(a, w, "tmp%d" % i)
                        except Exception:
                            pass
                        R.sweep(a, w)
            except Exception as e:   # pragma: no cover
                errors.append(e)
            finally:
                a.close()

        threads = [threading.Thread(target=binder), threading.Thread(target=collector)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        self.assertEqual(errors, [])
        self.assertEqual(self.dangling(w), [])
        for h in heads:
            self.assertIn("asset:a", self.models.read(w, h))

    def test_ac_1_53_content_is_keyed_by_workspace(self):
        w1, w2 = self.ws(), self.ws("t2")
        r1 = self.models.commit(w1, [asset("same")], author="ed", expected_head=None)
        r2 = self.models.commit(w2, [asset("same")], author="ed", expected_head=None)
        self.assertEqual(r1["manifest_id"], r2["manifest_id"])   # identical content, two rows
        # Bound to w2, w1's revision cannot be read or bound as a fork base.
        with self.assertRaises(M.NotFound):
            self.models.read(w2, r1["revision"])
        with self.assertRaises(M.NotFound):
            self.models.fork(w2, "steal", r1["revision"])
        R.delete_workspace(self.admin, w2)
        self.assertEqual(set(self.models.read(w1, r1["revision"])), {"asset:same"})
        self.assertEqual(self.counts(w2), {"revision": 0, "manifest": 0, "manifest_page": 0, "entity_version": 0})

    # ------------------------------------------------------------------ PR 24 review follow-ups
    def test_an_idempotent_retry_keeps_its_outcome_after_the_revision_is_collected(self):
        w = self.ws()
        base = self.models.commit(w, [asset("a")], author="ed", expected_head=None)["revision"]
        self.models.fork(w, "scratch", base)
        first = self.models.commit(w, [asset("s")], author="ed", expected_head=base, branch="scratch", idempotency_key="k-1")
        R.retire_branch(self.admin, w, "scratch")
        with patch.dict(os.environ, {R.GATE: "1"}):
            self.assertEqual(R.sweep(self.admin, w)["revisions"], [first["revision"]])
        again = self.models.commit(w, [asset("s")], author="ed", expected_head=base, branch="scratch", idempotency_key="k-1")
        self.assertEqual((again["status"], again["revision"], again.get("collected")), ("committed", first["revision"], True))

    def test_a_run_submitted_during_a_sweep_pins_its_revisions(self):
        from cyberforge.twin import worker as W
        from cyberforge.validation import jobs
        w = self.ws()
        base = self.models.commit(w, [asset("a")], author="ed", expected_head=None)["revision"]
        self.models.fork(w, "scratch", base)
        tip = self.models.commit(w, [asset("s")], author="ed", expected_head=base, branch="scratch")["revision"]
        R.retire_branch(self.admin, w, "scratch")
        swept, real = {}, W.create_run

        def run_sweep():
            with patch.dict(os.environ, {R.GATE: "1"}):
                a = T.owner_admin(OWNER)
                try:
                    swept["report"] = R.sweep(a, w)
                finally:
                    a.close()

        def create_run(*args, **kw):
            # The revisions are read; the envelope (their pin) is not published yet. A sweep starts now.
            t = threading.Thread(target=run_sweep)
            swept["thread"] = t
            t.start()
            t.join(1.0)
            swept["finished_before_pin"] = not t.is_alive()
            return real(*args, **kw)

        with patch.object(W, "create_run", side_effect=create_run):
            run = jobs.submit(self.twin, self.models, w, "ed", tip, baseline=base)
        swept["thread"].join(10)
        self.assertFalse(swept["finished_before_pin"], "the sweep ran between reading the revisions and pinning them")
        self.assertEqual(swept["report"]["revisions"], [])
        jobs.drain(self.twin, self.models, w, "w")
        self.assertIn("aggregate", jobs.report(self.twin, w, run))


if __name__ == "__main__":
    unittest.main()
