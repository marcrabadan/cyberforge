"""Track O-2: keyed redaction with key custody on PostgreSQL (AC-2.7, AC-2.11 – AC-2.15)."""
import ast
import base64
import hashlib
import hmac
import io
import logging
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from cyberforge import redaction_keys as K
from cyberforge.twin import authz, redaction
from cyberforge.twin import store as T
from cyberforge.twin import worker as W

ROOT = Path(__file__).resolve().parent.parent
CONFIGS = sorted((ROOT / "tests/reference/phase4/t-redact").rglob("*.c*"))
OWNER, APP, PW = T.default_dsns()


def canaries():
    out = set()
    for f in CONFIGS:
        for line in f.read_text().splitlines():
            for word in line.split():
                if word.startswith("CANARY-"):
                    out.add(word)
    return out


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class O2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        T.migrate(OWNER, PW)
        K.migrate(OWNER)
        cls.admin = T.owner_admin(OWNER)
        cls.twin = T.Twin(APP, pool_size=4)
        cls.dir = tempfile.TemporaryDirectory()
        cls.kek = Path(cls.dir.name) / "redaction.kek"
        cls.kek.write_text(os.urandom(32).hex())
        cls.env = patch.dict(os.environ, {"CYBERFORGE_REDACTION_KEK_FILE": str(cls.kek)})
        cls.env.start()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop(); cls.twin.close(); cls.admin.close(); cls.dir.cleanup()

    def ws(self):
        w = "t1/o2-" + uuid.uuid4().hex[:10]
        authz.create_workspace(self.admin, w, "t1")
        authz.grant(self.admin, "ingest", w, "editor")
        return w

    def ingest(self, custody, w, job="job-1"):
        """Redact every fixture config and store it the way the import would: blob plus a job payload."""
        tokens = {}
        for f in CONFIGS:
            out, n, epoch = custody.redact(w, f.read_text(), job)
            with self.twin.tx(w) as c:
                self.twin._put_blob(c, w, {"path": f.name, "config": out})
            tokens[f] = (out, n, epoch)
        W.create_run(self.twin, w, "ingest", [{"id": "parse", "gating": True, "questions": ["parse"]}],
                     {"parse": {"configs": [t[0] for t in tokens.values()]}})
        return tokens

    def dump(self, w):
        """Every row of every table that holds this workspace's data, as the attacker of AC-2.11 would see it."""
        rows = []
        for (table,) in self.admin.execute("SELECT table_schema||'.'||table_name FROM information_schema.columns "
                                           "WHERE column_name='workspace' AND table_schema IN ('twin','model')").fetchall():
            rows += [r[0] for r in self.admin.execute(f"SELECT t::text FROM {table} t WHERE workspace=%s", (w,)).fetchall()]
        return rows

    # ------------------------------------------------------------------ AC-2.7
    def test_ac_2_7_canaries_never_stored_logged_or_queued(self):
        w, c = self.ws(), K.Custody(self.twin)
        log = io.StringIO()
        handler = logging.StreamHandler(log)
        logging.getLogger().addHandler(handler); logging.getLogger().setLevel(logging.DEBUG)
        try:
            tokens = self.ingest(c, w)
        finally:
            logging.getLogger().removeHandler(handler)
        blob = "\n".join(self.dump(w)) + log.getvalue()
        found = sorted(x for x in canaries() if x in blob)
        self.assertEqual(found, [])
        self.assertGreater(len(canaries()), 5)
        # Redacted configs keep their structure: same lines, and every secret line still matches its rule.
        for f, (out, n, _) in tokens.items():
            self.assertEqual(len(out.splitlines()), len(f.read_text().splitlines()))
            self.assertEqual(n, sum(1 for line in f.read_text().splitlines() if "CANARY-" in line), f.name)

    # ------------------------------------------------------------------ AC-2.11
    def test_ac_2_11_dictionary_attack_fails_without_the_key_and_succeeds_with_it(self):
        w, c = self.ws(), K.Custody(self.twin)
        tokens = self.ingest(c, w)
        dump = self.dump(w)
        found = [(kind, int(epoch), tag) for text, _, _ in tokens.values() for kind, epoch, tag in redaction.TOKEN.findall(text)]
        self.assertTrue(found)
        tags = {tag for _, _, tag in found}
        dictionary = sorted(canaries()) + ["public", "private", "cisco"]
        candidates = {v.encode() for row in dump for v in row.replace("(", " ").replace(")", " ").replace(",", " ").split()}

        def b32(mac):
            return base64.b32encode(mac[:16]).decode().rstrip("=")
        for secret in dictionary:
            s = secret.encode()
            guesses = {b32(hashlib.sha256(s).digest()), b32(hashlib.sha256(b"cf-redact-v1" + s).digest())}
            for kind, _, _ in found:
                guesses.add(b32(hashlib.sha256(b"cf-redact-v1\x00" + kind.encode() + b"\x00" + s).digest()))
                for key in candidates:
                    guesses.add(b32(hmac.new(key, b"cf-redact-v1\x00" + kind.encode() + b"\x00" + s, hashlib.sha256).digest()))
            self.assertFalse(guesses & tags, secret)
        # Positive control: with the unwrapped key the same attacker matches.
        key = c.key_for_test(w, 1)
        observed = {f"<<redacted:v1:{kind}:k{epoch}:{tag}>>" for kind, epoch, tag in found}
        hits = {redaction.token(key, kind, 1, s.encode()) for s in dictionary for kind, _, _ in found} & observed
        self.assertEqual(hits, observed)

    # ------------------------------------------------------------------ AC-2.12
    def test_ac_2_12_equality_semantics(self):
        w1, w2, c = self.ws(), self.ws(), K.Custody(self.twin)
        line = "snmp-server community CANARY-SAME RO\n"
        a, _, _ = c.redact(w1, line, "j1")
        b, _, _ = c.redact(w1, line, "j2")
        x, _, _ = c.redact(w2, line, "j3")
        d, _, _ = c.redact(w1, "snmp-server community CANARY-OTHER RO\n", "j4")
        tok = lambda s: redaction.TOKEN.search(s).group(0)
        self.assertEqual(K.secret_equality(tok(a), tok(b)), {"verdict": "EQUAL"})
        self.assertEqual(K.secret_equality(tok(a), tok(d)), {"verdict": "DIFFERENT"})
        self.assertNotEqual(tok(a), tok(x))

    # ------------------------------------------------------------------ AC-2.13
    def test_ac_2_13_key_separation_and_unwrap_audit(self):
        api_modules = ["cyberforge/api.py", "cyberforge/api_v2.py", "cyberforge/changes.py", "cyberforge/httpguard.py"]
        for m in api_modules:
            tree = ast.parse((ROOT / m).read_text())
            names = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
            mods = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            self.assertNotIn("redaction_keys", names | {x.split(".")[-1] for x in mods}, m)
            self.assertNotIn("CYBERFORGE_REDACTION_KEK_FILE", (ROOT / m).read_text(), m)
        with patch.dict(os.environ, {"CYBERFORGE_REDACTION_KEK_FILE": ""}):
            with self.assertRaises(K.KeyUnavailable):
                K.Custody(self.twin)
        with patch.dict(os.environ, {"CYBERFORGE_DATA_KEK_FILE": str(self.kek)}):
            with self.assertRaises(K.KeyUnavailable):
                K.Custody(self.twin)
        # The runtime role cannot rewrite or remove wrapped keys.
        import psycopg
        w, c = self.ws(), K.Custody(self.twin)
        c.redact(w, "enable secret 0 CANARY-X\n", "job-77")
        with self.twin.tx(w) as conn:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("UPDATE twin.redaction_key SET wrapped=NULL WHERE workspace=%s", (w,))
        with self.twin.tx(w) as conn:
            rows = conn.execute("SELECT action, detail, run FROM twin.audit WHERE workspace=%s AND action='redaction.unwrap:ok'", (w,)).fetchall()
        self.assertEqual(rows, [("redaction.unwrap:ok", '{"epoch": 1}', "job-77")])

    # ------------------------------------------------------------------ AC-2.14
    def test_ac_2_14_rotation(self):
        w, c = self.ws(), K.Custody(self.twin)
        a, _, e1 = c.redact(w, "enable secret 0 CANARY-R\n", "j1")
        self.assertEqual(c.rotate(w), 2)
        b, _, e2 = c.redact(w, "enable secret 0 CANARY-R\n", "j2")
        self.assertEqual((e1, e2), (1, 2))
        self.assertIn(":k2:", b)
        tok = lambda s: redaction.TOKEN.search(s).group(0)
        self.assertEqual(K.secret_equality(tok(a), tok(b)), {"verdict": "UNKNOWN", "reason": "different redaction epochs"})

    # ------------------------------------------------------------------ AC-2.15
    def test_ac_2_15_workspace_deletion_destroys_keys(self):
        w, c = self.ws(), K.Custody(self.twin)
        text, _, _ = c.redact(w, "enable secret 0 CANARY-S\n", "j1")
        c.rotate(w)
        authz.delete_workspace(self.twin, self.admin, "ingest", w)
        for epoch in (1, 2):
            with self.assertRaises(K.KeyUnavailable):
                c.key_for_test(w, epoch)
        wrapped = self.admin.execute("SELECT count(*) FROM twin.redaction_key WHERE workspace=%s AND (wrapped IS NOT NULL OR nonce IS NOT NULL)", (w,)).fetchone()[0]
        self.assertEqual(wrapped, 0)
        self.assertIn("<<redacted:v1:enable-secret:k1:", text)

    # ------------------------------------------------------------------ PR 21 review follow-ups
    def test_raw_binary_kek_keeps_whitespace_bytes(self):
        for raw in (b"\x20" + b"\x01" * 31, b"\x02" * 31 + b"\n"):
            path = Path(self.dir.name) / ("raw-" + uuid.uuid4().hex[:6])
            path.write_bytes(raw)
            with patch.dict(os.environ, {"CYBERFORGE_REDACTION_KEK_FILE": str(path)}):
                self.assertEqual(K._read_key_file("CYBERFORGE_REDACTION_KEK_FILE"), raw)
        path = Path(self.dir.name) / "hex-newline"
        path.write_text("ab" * 32 + "\n")
        with patch.dict(os.environ, {"CYBERFORGE_REDACTION_KEK_FILE": str(path)}):
            self.assertEqual(K._read_key_file("CYBERFORGE_REDACTION_KEK_FILE"), bytes.fromhex("ab" * 32))
        path.write_text("zz" * 32)
        with patch.dict(os.environ, {"CYBERFORGE_REDACTION_KEK_FILE": str(path)}):
            with self.assertRaises(K.KeyUnavailable):
                K._read_key_file("CYBERFORGE_REDACTION_KEK_FILE")

    def test_first_epoch_is_created_once_under_concurrent_first_use(self):
        w, c = self.ws(), K.Custody(self.twin)
        # Both callers saw no epoch before either created one (the race), then initialize.
        with patch.object(c, "current_epoch", return_value=None):
            _, _, e1 = c.redact(w, "enable secret 0 CANARY-A\n", "j1")
            _, _, e2 = c.redact(w, "enable secret 0 CANARY-A\n", "j2")
        self.assertEqual((e1, e2), (1, 1))


if __name__ == "__main__":
    unittest.main()
