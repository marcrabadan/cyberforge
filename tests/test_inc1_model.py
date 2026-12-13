"""Increment 1, slice 1: the versioned model store on PostgreSQL (AC-1.1, 1.2, 1.3, 1.11, 1.12, 1.31)."""
import os
import threading
import unittest
import uuid

from cyberforge.model import entities as E
from cyberforge.model import store as S

OWNER, APP, PASSWORD = S.default_dsns()

def asset(i, kind="server", name=None, crit=3, zone="z"):
    return {"op": "put", "entity": {"kind": "asset", "id": i, "attrs": {"type": kind, "hostname": name or i, "zone": zone, "criticality": crit}}}

def rel(s, t, kind="depends_on", group=""):
    return {"op": "put", "entity": {"kind": "relationship", "id": E.relationship_id(s, t, kind), "attrs": {"group": group} if group else {}}}

@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class ModelStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        S.migrate(OWNER, PASSWORD)
        cls.db = S.ModelStore(APP, pool_size=12)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def ws(self, tenant="t1"):
        w = "ws-" + uuid.uuid4().hex[:10]
        S.create_workspace(OWNER, w, tenant)
        return w

    def seed(self, w):
        return self.db.commit(w, [asset("app", "service"), asset("host"), rel("app", "host", "runs_on")], author="alice", expected_head=None)

    def test_ac_1_1_no_op_rule(self):
        w = self.ws(); r1 = self.seed(w)
        same = self.db.commit(w, [asset("app", "service")], author="alice", expected_head=r1["revision"])
        self.assertEqual(same["status"], "empty-change-set")
        self.assertEqual(self.db.head(w), r1["revision"])
        with self.db.tx(w) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM model.revision WHERE workspace=%s", (w,)).fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT count(*) FROM model.manifest WHERE workspace=%s", (w,)).fetchone()[0], 1)

    def test_ac_1_11_a_b_a(self):
        w = self.ws(); r1 = self.seed(w)
        r2 = self.db.commit(w, [{"op": "update", "kind": "asset", "id": "host", "attrs": {"hostname": "renamed"}}], author="bob", expected_head=r1["revision"])
        r3 = self.db.commit(w, [{"op": "update", "kind": "asset", "id": "host", "attrs": {"hostname": "host"}}], author="bob", expected_head=r2["revision"])
        self.assertEqual(len({r1["revision"], r2["revision"], r3["revision"]}), 3)
        self.assertEqual(r3["manifest_id"], r1["manifest_id"]); self.assertNotEqual(r2["manifest_id"], r1["manifest_id"])
        self.assertEqual(self.db.revision(w, r3["revision"])["parent"], r2["revision"])
        self.assertEqual(self.db.ancestry(w, r3["revision"]), [r3["revision"], r2["revision"], r1["revision"]])
        self.assertEqual(self.db.read(w, r1["revision"]), self.db.read(w, r3["revision"]))
        self.assertEqual(self.db.diff(w, r1["revision"], r2["revision"]), {"added": [], "removed": [], "changed": ["asset:host"]})
        self.assertIsNone(self.db.verify_chain(w, r3["revision"]))
        with self.db.tx(w) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM model.manifest WHERE workspace=%s", (w,)).fetchone()[0], 2)

    def test_ac_1_2_concurrent_updates_one_winner(self):
        w = self.ws(); head = self.seed(w)["revision"]
        results, lock = [], threading.Lock()
        def worker(n):
            try:
                r = self.db.commit(w, [asset("n%02d" % n)], author="u%d" % n, expected_head=head)
                out = ("ok", r["revision"])
            except S.HeadMoved:
                out = ("409", None)
            with lock: results.append(out)
        threads = [threading.Thread(target=worker, args=(n,)) for n in range(50)]
        for t in threads: t.start()
        for t in threads: t.join()
        winners = [r for s, r in results if s == "ok"]
        self.assertEqual(len(winners), 1); self.assertEqual(len(results), 50)
        self.assertEqual(self.db.head(w), winners[0])
        self.assertEqual(self.db.revision(w, winners[0])["parent"], head)

    def _race(self, n, fn):
        results, lock = [], threading.Lock()
        def run(i):
            try: out = ("ok", fn(i))
            except S.HeadMoved: out = ("409", None)
            with lock: results.append(out)
        threads = [threading.Thread(target=run, args=(i,)) for i in range(n)]
        for t in threads: t.start()
        for t in threads: t.join()
        return results

    def test_concurrent_first_commits_one_winner(self):
        w = self.ws()
        results = self._race(20, lambda i: self.db.commit(w, [asset("first%02d" % i)], author="u", expected_head=None)["revision"])
        winners = [r for s, r in results if s == "ok"]
        self.assertEqual(len(winners), 1); self.assertEqual(self.db.ancestry(w, self.db.head(w)), winners)

    def test_overlapping_retries_with_one_key_materialize_once(self):
        w = self.ws(); head = self.seed(w)["revision"]
        results = self._race(20, lambda i: self.db.commit(w, [asset("x")], author="a", expected_head=head, idempotency_key="same")["revision"])
        self.assertEqual({r for s, r in results}, {self.db.head(w)})
        with self.db.tx(w) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM model.revision WHERE workspace=%s", (w,)).fetchone()[0], 2)

    def test_whole_revision_validation_names_entities(self):
        w = self.ws(); r1 = self.seed(w)
        with self.assertRaises(E.ValidationFailed) as ctx:
            self.db.commit(w, [{"op": "update", "kind": "asset", "id": "host", "attrs": {"type": "router"}}], author="a", expected_head=r1["revision"])
        self.assertEqual(ctx.exception.errors[0]["entity"], "app → host")
        with self.assertRaises(E.ValidationFailed):
            self.db.commit(w, [{"op": "remove", "kind": "asset", "id": "host"}], author="a", expected_head=r1["revision"])
        self.assertEqual(self.db.head(w), r1["revision"])

    def test_idempotent_retry(self):
        w = self.ws(); r1 = self.seed(w)
        a = self.db.commit(w, [asset("x")], author="a", expected_head=r1["revision"], idempotency_key="k1")
        b = self.db.commit(w, [asset("x")], author="a", expected_head=r1["revision"], idempotency_key="k1")
        self.assertEqual(b["revision"], a["revision"]); self.assertTrue(b["replayed"])

    def test_ac_1_12_immutable_and_tamper_evident(self):
        import psycopg
        w = self.ws(); r1 = self.seed(w)
        r2 = self.db.commit(w, [asset("x")], author="a", expected_head=r1["revision"])
        for sql in ("UPDATE model.revision SET author='mallory' WHERE workspace=%s", "DELETE FROM model.revision WHERE workspace=%s",
                    "UPDATE model.entity_version SET body='{}' WHERE workspace=%s", "DELETE FROM model.change_set WHERE workspace=%s"):
            with self.assertRaises(psycopg.errors.InsufficientPrivilege, msg=sql):
                with self.db.tx(w) as c: c.execute(sql, (w,))
        with psycopg.connect(OWNER, autocommit=True) as c:
            c.execute("ALTER TABLE model.revision DISABLE TRIGGER only_materialization")
            try:
                c.execute("UPDATE model.revision SET author='mallory' WHERE workspace=%s AND id=%s", (w, r1["revision"]))
            finally:
                c.execute("ALTER TABLE model.revision ENABLE TRIGGER only_materialization")
        self.assertEqual(self.db.verify_chain(w, r2["revision"]), r1["revision"])

    def test_ac_1_3_no_model_write_outside_materialization(self):
        import psycopg
        w = self.ws(); self.seed(w)
        for t, sql in (("entity_version", "INSERT INTO model.entity_version(workspace,digest,body) VALUES (%s,'sha256:x','{}')"),
                       ("manifest_page", "INSERT INTO model.manifest_page(workspace,digest,entries) VALUES (%s,'sha256:x','{}')")):
            with self.assertRaises(psycopg.errors.InsufficientPrivilege, msg=t):
                with self.db.tx(w) as c: c.execute(sql, (w,))

    def test_ac_1_31_workspace_scoped_content(self):
        a, b = self.ws("tenant-a"), self.ws("tenant-b")
        ra, rb = self.seed(a), self.seed(b)
        self.assertEqual(ra["manifest_id"], rb["manifest_id"])
        with self.db.tx(a) as c:
            rows = c.execute("SELECT DISTINCT workspace FROM model.manifest WHERE id=%s", (ra["manifest_id"],)).fetchall()
        self.assertEqual(rows, [(a,)])
        with self.assertRaises(S.NotFound):
            self.db.revision(a, rb["revision"])
        self.assertIsNone(self.db.head("ws-does-not-exist"))

    def test_one_edit_rewrites_one_page(self):
        w = self.ws()
        r1 = self.db.commit(w, [asset("a%04d" % i) for i in range(2000)], author="a", expected_head=None)
        with self.db.tx(w) as c: before = c.execute("SELECT count(*) FROM model.manifest_page WHERE workspace=%s", (w,)).fetchone()[0]
        self.db.commit(w, [{"op": "update", "kind": "asset", "id": "a0001", "attrs": {"hostname": "x"}}], author="a", expected_head=r1["revision"])
        with self.db.tx(w) as c: after = c.execute("SELECT count(*) FROM model.manifest_page WHERE workspace=%s", (w,)).fetchone()[0]
        self.assertEqual(after - before, 1)

if __name__ == "__main__":
    unittest.main()
