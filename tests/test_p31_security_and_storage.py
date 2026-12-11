"""Project Phase 3.1 diagnostics for SEC-01 (workspace authorization), DATA-01 (pinned storage),
SEC-04 (canonical redaction tokens) and SEC-03 (audit checkpoint). Fixtures 11, 12 and 13.

Expected values come from hand-written JSON and, for SEC-04, from vectors computed with OpenSSL
and coreutils outside Python.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import threading
import unittest
from pathlib import Path

from diagnostics.phase3_1 import audit as A
from diagnostics.phase3_1 import authz as Z
from diagnostics.phase3_1 import redaction as R
from diagnostics.phase3_1 import storage as S

FIX = Path(__file__).resolve().parent / "fixtures" / "phase3_1"
AUTHZ = json.loads((FIX / "authorization_matrix.json").read_text())
VEC = json.loads((FIX / "redaction_vectors.json").read_text())


class WorkspaceAuthorizationTest(unittest.TestCase):  # fixture 11
    def test_matrix(self):
        w = Z.World(AUTHZ["workspaces"], AUTHZ["grants"])
        for aid, ws in AUTHZ["seed_artifacts"].items():
            w.artifacts[aid] = {"workspace": ws, "job": None}
        for op in AUTHZ["ops"]:
            t = op["t"]
            kind = op["op"]
            if kind == "enqueue":
                got = w.enqueue(op["job"], op["actor"], op["ws"], op["refs"], t, op.get("cache_key"))
            elif kind == "claim":
                got = w.claim(op["job"], t)
            elif kind == "publish":
                got = w.publish(op["job"], op["artifact"], op["inputs"], t)
            elif kind == "download":
                got = w.download(op["principal"], op["artifact"], t)
            elif kind == "create_link":
                got = w.create_link(op["link"], op["principal"], op["artifact"], t)
            elif kind == "use_link":
                got = w.use_link(op["link"], t)
            elif kind == "revoke":
                w.revoke(op["principal"], op["ws"], t)
                continue
            with self.subTest(n=op["n"], op=kind, why=op.get("why", "")):
                self.assertEqual(got, op["expect"])
        fin = AUTHZ["expect_final"]
        published = {a: v["workspace"] for a, v in w.artifacts.items() if a not in AUTHZ["seed_artifacts"]}
        self.assertEqual(published, fin["published"])
        for a in fin["never_published"]:
            self.assertNotIn(a, w.artifacts)
        for j, st in fin["job_states"].items():
            self.assertEqual(w.jobs[j]["state"], st)
        # Zero forbidden effects: every recorded download was by a principal granted that workspace.
        for eff in w.effects:
            if eff[0] == "download":
                ws = w.artifacts[eff[1]]["workspace"]
                self.assertIn((eff[2], ws), w.grants)

    def test_job_identity_is_immutable_under_concurrent_assignment_and_replay(self):
        w = Z.World({"W": "T", "S": "T"}, [("a", "W", "editor"), ("b", "W", "editor"), ("a", "S", "editor")])
        barrier = threading.Barrier(2)
        def submit(actor):
            barrier.wait(timeout=5)
            return w.enqueue("job", actor, "W", [], 0, "key")
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = dict(zip(("a", "b"), pool.map(submit, ("a", "b"))))
        self.assertCountEqual(outcomes.values(), ["ALLOW", "DENY"])
        actor = w.jobs["job"]["actor"]
        self.assertEqual(outcomes[actor], "ALLOW")
        self.assertEqual(w.claim("job", 1), "CLAIMED")
        before = deepcopy(w.jobs)
        self.assertEqual(w.enqueue("job", actor, "W", [], 2, "key"), "ALLOW")
        self.assertEqual(w.enqueue("job", actor, "W", [], 2, "other"), "DENY")
        self.assertEqual(w.enqueue("job", "a", "S", [], 2, "key"), "DENY")
        self.assertEqual(w.jobs, before)
        self.assertEqual(w.publish("job", "report", [], 3), "ALLOW")
        self.assertEqual(w.enqueue("job", actor, "W", [], 4, "key"), "ALLOW")
        self.assertEqual(w.publish("job", "report", [], 4), "ALLOW")
        self.assertEqual(w.claim("job", 4), "DENY")
        self.assertEqual(w.effects, [("published", "report", "W")])
        w.revoke(actor, "W", 5)
        self.assertEqual(w.enqueue("job", actor, "W", [], 6, "key"), "DENY")
        self.assertEqual(w.publish("job", "report", [], 6), "DENY")

    def test_existing_artifact_ownership_is_checked_independently(self):
        w = Z.World({"local": "T", "sibling": "T"}, [("editor", "local", "editor")])
        w.artifacts["reserved"] = {"workspace": "sibling", "job": "fixture"}
        w.cache[("local", "key")] = "reserved"
        self.assertEqual(w.enqueue("fixture", "editor", "local", [], 0, "key"), "ALLOW")
        self.assertEqual(w.claim("fixture", 1), "CLAIMED")
        before = deepcopy((w.jobs, w.artifacts, w.cache, w.effects))
        self.assertEqual(w.publish("fixture", "reserved", [], 2), "DENY")
        self.assertEqual((w.jobs, w.artifacts, w.cache, w.effects), before)


class PinnedStorageTest(unittest.TestCase):  # fixture 12
    BLOB = b"redacted fw1 config v7"

    def test_review_counterexample_reproduces_on_the_tenant_shared_naive_design(self):
        n = S.TenantSharedNaiveStore()
        d = n.put("T1", self.BLOB)                    # old, unreferenced, older than the grace period
        marked = n.mark("T1")                          # collector for workspace A marks it
        n.bind("T1", "W2", "rev-9", d)                 # workspace B binds it under B's own lock
        n.sweep(marked)
        self.assertFalse(n.readable("T1", d))         # the committed B revision now dangles

    def test_rebinding_between_mark_and_sweep_cannot_lose_pinned_bytes(self):
        st = S.WorkspaceStore()
        self.assertFalse(st.destructive_gc)
        da = st.put("W1", self.BLOB)
        st.bind("W1", "run-1", da)
        st.unbind("W1", "run-1", da)                   # aged, unreferenced in W1
        marked = st.mark("W1")
        self.assertEqual(marked, {("W1", da)})
        with self.assertRaises(KeyError):              # W2 cannot bind W1's object at all
            st.bind("W2", "rev-9", da)
        db = st.put("W2", self.BLOB)                   # W2 stores its own copy
        st.bind("W2", "rev-9", db)
        st.bind("W1", "rev-3", da)                     # W1 itself re-binds between mark and sweep
        self.assertEqual(st.gc("W1")["deleted"], [])  # Project Phase 4: destructive GC disabled
        self.assertEqual(st.safe_sweep("W1", marked), [])  # gated protocol: final re-check keeps it
        self.assertEqual(st.read("W1", da), self.BLOB)
        st.delete_workspace("W1")
        self.assertEqual(st.read("W2", db), self.BLOB)  # deleting W1 leaves W2's pins intact

    def test_concurrent_binders_and_collector_leave_every_pin_readable(self):
        st = S.WorkspaceStore()
        lock = threading.Lock()                         # the workspace serialization domain
        blobs = [f"object-{i}".encode() for i in range(200)]
        digests = [st.put("W1", b) for b in blobs]

        def binder(start):
            for i in range(start, 200, 2):
                with lock:
                    st.bind("W1", f"rev-{i}", digests[i])

        def collector():
            for _ in range(50):
                with lock:
                    marked = st.mark("W1")
                with lock:
                    st.safe_sweep("W1", marked)
        ts = [threading.Thread(target=binder, args=(0,)), threading.Thread(target=binder, args=(1,)), threading.Thread(target=collector)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        for key, refs in st.refs.items():
            if refs:
                self.assertEqual(st.read(*key), blobs[digests.index(key[1])])


class RedactionTokenTest(unittest.TestCase):  # fixture 13
    def test_both_implementations_match_the_external_vectors(self):
        for v in VEC["vectors"]:
            key = bytes.fromhex(VEC["keys"][v["key"]])
            secret = v["secret_utf8"].encode("utf-8")
            if "secret_hex" in v:
                self.assertEqual(secret.hex(), v["secret_hex"])
            want = f"<<redacted:v1:{v['kind']}:k{v['epoch']}:{v['tag']}>>"
            with self.subTest(vector=v["id"]):
                self.assertEqual(R.token_a(key, v["kind"], v["epoch"], secret), want)
                self.assertEqual(R.token_b(key, v["kind"], v["epoch"], secret), want)
                self.assertEqual(R.parse(want)["tag"], v["tag"])

    def test_noncanonical_and_unknown_tokens_are_rejected(self):
        for r in VEC["rejected_tokens"]:
            with self.subTest(why=r["why"]):
                with self.assertRaises(ValueError):
                    R.parse(r["token"])

    def test_comparisons(self):
        for c in VEC["comparisons"]:
            with self.subTest(why=c.get("why", c["expect"])):
                self.assertEqual(R.compare(c["a"], c["b"]), c["expect"])

    def test_implementations_agree_on_many_generated_inputs(self):
        import os
        for i in range(500):
            key, secret = os.urandom(32), os.urandom(1 + i % 40)
            kind = ("psk", "snmp-community", "password", "tacacs-key")[i % 4]
            ta, tb = R.token_a(key, kind, i, secret), R.token_b(key, kind, i, secret)
            self.assertEqual(ta, tb)
            self.assertIn(R.parse(ta)["tag"][-1], R.CANONICAL_LAST)

    def test_invalid_inputs(self):
        k = bytes(32)
        for args in ((bytes(31), "psk", 1, b"x"), (k, "PSK", 1, b"x"), (k, "psk", -1, b"x"), (k, "psk", 1, b""), (k, "psk", 2 ** 32, b"x")):
            with self.assertRaises(ValueError):
                R.token_a(*args)


class AuditCheckpointTest(unittest.TestCase):
    def test_restored_prefix_is_detected_only_with_an_independent_checkpoint(self):
        anchor = b"anchor-key-held-outside-the-writer-boundary-0001"
        events = [{"seq": i, "op": "approve" if i == 4 else "edit"} for i in range(1, 6)]
        heads = A.chain(events)
        cp = A.checkpoint(anchor, "T1", 5, heads[4])
        self.assertEqual(A.verify(events, "T1", cp, anchor), "VERIFIED")
        prefix = events[:3]                               # a consistent earlier backup restored
        self.assertEqual(A.verify(prefix, "T1"), "UNANCHORED")
        self.assertEqual(A.verify(prefix, "T1", cp, anchor), "TRUNCATED")
        forged = events[:3] + [{"seq": 4, "op": "edit"}] + events[4:]    # the approval at seq 4 rewritten
        self.assertNotEqual(forged, events)
        self.assertEqual(A.verify(forged, "T1", cp, anchor), "FORKED")
        self.assertEqual(A.verify(events, "T1", dict(cp, head="0" * 64), anchor), "INVALID_CHECKPOINT")


if __name__ == "__main__":
    unittest.main()
