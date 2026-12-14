"""Increment 1, slice 10: signed webhooks for validation completed, invariant violated and change-state transitions,
with retry and lease semantics, verified with a test receiver over HTTPS (AC-1.26)."""
import functools
import ipaddress
import json
import os
import ssl
import tempfile
import threading
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from cyberforge.twin import outbox

import test_inc1_changes as C
from test_inc1_changes import OWNER, asset, invariant, rel

SECRET = "test-receiver-signing-secret-0123456789abcdef"


def certificate(directory):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    cert_path, key_path = os.path.join(directory, "cert.pem"), os.path.join(directory, "key.pem")
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return cert_path, key_path


class Receiver:
    """An HTTPS endpoint that checks each signature and answers from a script of status codes (default 200)."""

    def __init__(self):
        self.dir = tempfile.mkdtemp()
        cert, key = certificate(self.dir)
        self.got, self.script, self.lock = [], [], threading.Lock()
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                headers = {k: self.headers[k] for k in ("X-CyberForge-Event", "X-CyberForge-Timestamp", "X-CyberForge-Signature", "X-CyberForge-Attempt")}
                with receiver.lock:
                    status = receiver.script.pop(0) if receiver.script else 200
                    receiver.got.append({"headers": headers, "event": json.loads(raw), "valid": outbox.verify(SECRET, headers, raw),
                                         "raw": raw, "status": status})
                self.send_response(status)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_ctx.load_cert_chain(cert, key)
        self.server.socket = server_ctx.wrap_socket(self.server.socket, server_side=True)
        self.url = "https://localhost:%d/hooks/cyberforge" % self.server.server_address[1]
        self.client = ssl.create_default_context(cafile=cert)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def transport(self):
        return functools.partial(outbox.post, context=self.client)

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@unittest.skipUnless(OWNER, "PostgreSQL service not configured")
class Webhooks(unittest.TestCase):
    call = C.ChangesApi.call
    propose = C.ChangesApi.propose
    validated = C.ChangesApi.validated

    @classmethod
    def setUpClass(cls):
        cls.receiver = Receiver()
        cls.hooks = patch.dict(os.environ, {"CYBERFORGE_WEBHOOKS_JSON": json.dumps({"t1": {"url": cls.receiver.url, "secret": SECRET}})})
        cls.hooks.start()
        C.ChangesApi.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        C.ChangesApi.tearDownClass.__func__(cls)
        cls.hooks.stop()
        cls.receiver.close()

    def setUp(self):
        C.ChangesApi.setUp(self)
        self.svc = self.v2.service()
        with self.receiver.lock:
            self.receiver.got.clear()
            self.receiver.script.clear()

    def deliver(self, **kw):
        return outbox.drain(self.svc.twin, self.ws, transport=self.receiver.transport(), **kw)

    def received(self):
        return [g["event"] for g in self.receiver.got]

    # ------------------------------------------------------------------ AC-1.26 events
    def test_ac_1_26_lifecycle_events_are_delivered_signed_with_envelope_ids(self):
        ch = self.validated([asset("extra")])
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve").status_code, 200)
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/record").status_code, 200)
        out = self.deliver()
        self.assertEqual([o["status"] for o in out], ["sent"] * 5)
        self.assertTrue(all(g["valid"] for g in self.receiver.got))
        ev = self.received()
        self.assertEqual([(e["type"], e["data"].get("to")) for e in ev],
                         [("change.state_changed", "materialized"), ("change.state_changed", "validating"), ("validation.completed", None),
                          ("change.state_changed", "approved"), ("change.state_changed", "recorded")])
        self.assertEqual([e["data"].get("from") for e in ev if e["type"] == "change.state_changed"], [None, "materialized", "validating", "approved"])
        self.assertEqual(sorted(e["sequence"] for e in ev), [e["sequence"] for e in ev])
        self.assertEqual(len({e["id"] for e in ev}), 5)
        env = self.call("GET", "/runs/" + ch["run"]).json()["envelope"]
        done = ev[2]["data"]
        self.assertEqual((done["run"], done["revision"], done["manifest_id"], done["baseline_revision"], done["baseline_manifest_id"]),
                         (ch["run"], env["revision_id"], env["manifest_id"], env["baseline_revision_id"], env["baseline_manifest_id"]))
        self.assertEqual((done["state"], done["aggregate"], done["exit_code"]), ("COMPLETED", "PASS", 0))
        for e in ev[3:]:
            self.assertEqual((e["data"]["change"], e["data"]["run"], e["data"]["revision"], e["data"]["manifest_id"], e["data"]["baseline_manifest_id"]),
                             (ch["id"], ch["run"], env["revision_id"], env["manifest_id"], env["baseline_manifest_id"]))
        self.assertEqual({e["workspace"] for e in ev}, {self.ws})
        self.assertEqual(self.deliver(), [])   # nothing left; sent events are not sent again

    def test_ac_1_26_invariant_violated(self):
        ch = self.validated([invariant("app", "critical"), rel("app", "solo"), asset("solo")])
        self.assertEqual(ch["verdict"]["aggregate"], "FAIL")
        self.deliver()
        inv = [e for e in self.received() if e["type"] == "invariant.violated"]
        self.assertEqual(len(inv), 1)
        self.assertEqual(inv[0]["data"]["run"], ch["run"])
        self.assertIn("invariant inv-app", inv[0]["data"]["witness"])
        done = next(e for e in self.received() if e["type"] == "validation.completed")
        self.assertEqual((done["data"]["aggregate"], done["data"]["exit_code"]), ("FAIL", 1))
        self.assertEqual(inv[0]["data"]["manifest_id"], done["data"]["manifest_id"])

    # ------------------------------------------------------------------ retry and lease
    def test_ac_1_26_retry_with_backoff_then_success(self):
        self.propose([asset("extra")])
        self.receiver.script[:] = [500, 503]
        t0 = datetime.now(timezone.utc)
        tr = self.receiver.transport()
        first = outbox.deliver_once(self.svc.twin, self.ws, now=t0, transport=tr)
        self.assertEqual((first["attempt"], first["status"]), (1, "pending"))
        self.assertIsNone(outbox.deliver_once(self.svc.twin, self.ws, now=t0 + timedelta(seconds=59), transport=tr))   # backoff 1 min
        second = outbox.deliver_once(self.svc.twin, self.ws, now=t0 + timedelta(minutes=1), transport=tr)
        self.assertEqual((second["attempt"], second["status"]), (2, "pending"))
        self.assertIsNone(outbox.deliver_once(self.svc.twin, self.ws, now=t0 + timedelta(minutes=2, seconds=59), transport=tr))   # then 2 min
        third = outbox.deliver_once(self.svc.twin, self.ws, now=t0 + timedelta(minutes=3), transport=tr)
        self.assertEqual((third["attempt"], third["status"]), (3, "sent"))
        self.assertEqual([g["headers"]["X-CyberForge-Attempt"] for g in self.receiver.got], ["1", "2", "3"])
        self.assertEqual(len({g["headers"]["X-CyberForge-Event"] for g in self.receiver.got}), 1)   # one event id: receivers dedupe
        self.assertEqual(len({g["raw"] for g in self.receiver.got}), 1)                              # one body, re-signed per attempt
        self.assertTrue(all(g["valid"] for g in self.receiver.got))

    def test_ac_1_26_gives_up_after_max_attempts(self):
        self.propose([asset("extra")])
        self.receiver.script[:] = [500] * outbox.MAX_ATTEMPTS
        t, tr = datetime.now(timezone.utc), self.receiver.transport()
        statuses = []
        for _ in range(outbox.MAX_ATTEMPTS):
            r = outbox.deliver_once(self.svc.twin, self.ws, now=t, transport=tr)
            statuses.append(r["status"])
            t += timedelta(hours=5)
        self.assertEqual(statuses, ["pending"] * (outbox.MAX_ATTEMPTS - 1) + ["failed"])
        self.assertIsNone(outbox.deliver_once(self.svc.twin, self.ws, now=t + timedelta(days=1), transport=tr))
        self.assertEqual(len(self.receiver.got), outbox.MAX_ATTEMPTS)

    def test_ac_1_26_lease_excludes_a_second_deliverer_and_fences_a_stalled_one(self):
        self.propose([asset("extra")])
        t0, tr = datetime.now(timezone.utc), self.receiver.transport()
        seen = {}

        def stall():
            # While the first deliverer's lease is live, no one else can take the event.
            seen["live"] = outbox.deliver_once(self.svc.twin, self.ws, now=t0 + timedelta(seconds=29), transport=tr)
            # After it expires, another deliverer takes it over and settles it.
            seen["takeover"] = outbox.deliver_once(self.svc.twin, self.ws, now=t0 + timedelta(seconds=31), transport=tr)

        first = outbox.deliver_once(self.svc.twin, self.ws, now=t0, transport=tr, lease_s=30, after_send=stall)
        self.assertIsNone(seen["live"])
        self.assertEqual((seen["takeover"]["attempt"], seen["takeover"]["status"]), (2, "sent"))
        self.assertIsNone(first["status"])   # the stalled deliverer's settlement is fenced off
        self.assertEqual([e["status"] for e in outbox.events(self.svc.twin, self.ws)], ["sent"])
        self.assertEqual(len(self.receiver.got), 2)   # at least once: the receiver saw one event id twice
        self.assertEqual(len({g["headers"]["X-CyberForge-Event"] for g in self.receiver.got}), 1)

    def test_a_stale_lease_cannot_settle_over_the_current_one(self):
        self.propose([asset("extra")])
        t0, tr = datetime.now(timezone.utc), self.receiver.transport()
        held = {}

        def overtaken():
            # Another deliverer claims the expired lease and is still sending when the first one tries to settle.
            held["claim"] = outbox.claim(self.svc.twin, self.ws, now=t0 + timedelta(seconds=31), lease_s=30)

        first = outbox.deliver_once(self.svc.twin, self.ws, now=t0, transport=tr, lease_s=30, after_send=overtaken)
        self.assertIsNone(first["status"])
        self.assertEqual([e["status"] for e in outbox.events(self.svc.twin, self.ws)], ["sending"])   # still the second's
        job, lease = held["claim"]
        self.assertEqual(outbox.settle(self.svc.twin, self.ws, str(job["row"][0]), lease, False, job["attempt"], now=t0 + timedelta(seconds=32)),
                         "pending")

    def test_the_scheduler_delivers_due_events_across_workspaces(self):
        # Review follow-up: the deployed scheduler drains twin.outbox, not only the legacy project outbox.
        self.propose([asset("extra")])
        t0 = datetime.now(timezone.utc)
        self.assertIn(self.ws, outbox.due_workspaces(self.svc.twin, now=t0, limit=100000))
        delivered, failed = outbox.deliver_due(self.svc.twin, now=t0, transport=self.receiver.transport())
        self.assertGreaterEqual(delivered, 1)
        self.assertEqual(failed, 0)
        self.assertEqual([e["status"] for e in outbox.events(self.svc.twin, self.ws)], ["sent"])
        self.assertNotIn(self.ws, outbox.due_workspaces(self.svc.twin, now=t0, limit=100000))
        self.assertTrue(self.receiver.got and all(g["valid"] for g in self.receiver.got))
        # The scheduler's cycle runs the outbox pass.
        from cyberforge import scheduler
        with patch.object(outbox, "deliver_due", return_value=(0, 2)) as called, patch.object(scheduler.store, "list_projects", return_value=[]):
            self.assertEqual(scheduler.cycle(t0), 2)
        called.assert_called_once()

    # ------------------------------------------------------------------ signing, transactions, tenancy
    def test_signature_is_checked_by_the_receiver(self):
        self.propose([asset("extra")])
        self.deliver()
        g = self.receiver.got[0]
        self.assertTrue(outbox.verify(SECRET, g["headers"], g["raw"]))
        self.assertFalse(outbox.verify(SECRET, g["headers"], g["raw"].replace(b"materialized", b"recorded")))
        self.assertFalse(outbox.verify("another-secret-of-sufficient-length-000", g["headers"], g["raw"]))
        later = datetime.now(timezone.utc) + timedelta(seconds=outbox.TOLERANCE_S + 5)
        self.assertFalse(outbox.verify(SECRET, g["headers"], g["raw"], now=later))   # replay outside the window
        self.assertFalse(outbox.verify(SECRET, {}, g["raw"]))

    def test_events_commit_with_their_transaction_only(self):
        with self.assertRaises(RuntimeError):
            with self.svc.twin.tx(self.ws) as c:
                outbox.enqueue(c, self.ws, "change.state_changed", {"change": "x"})
                raise RuntimeError("rolled back")
        self.assertEqual(outbox.events(self.svc.twin, self.ws), [])
        # A refused lifecycle step writes no event either.
        ch = self.propose([asset("extra")])
        self.assertEqual(self.call("POST", "/changes/" + ch["id"] + "/approve").status_code, 409)
        self.assertEqual([e["data"]["to"] for e in outbox.events(self.svc.twin, self.ws)], ["materialized"])

    def test_no_endpoint_no_events_and_no_cross_workspace_view(self):
        ws2 = "ws" + uuid.uuid4().hex[:10]
        from cyberforge.model import store as M
        from cyberforge.twin import authz
        M.create_workspace(OWNER, ws2, "t2")
        authz.create_workspace(self.admin, ws2, "t2")
        with self.svc.twin.tx(ws2) as c:
            self.assertIsNone(outbox.enqueue(c, ws2, "change.state_changed", {"change": "x"}))   # t2 has no endpoint
        self.assertEqual(outbox.events(self.svc.twin, ws2), [])
        self.propose([asset("extra")])
        self.assertEqual(len(outbox.events(self.svc.twin, self.ws)), 1)
        self.assertIsNone(outbox.deliver_once(self.svc.twin, ws2, transport=self.receiver.transport()))
        with self.svc.twin.tx(ws2) as c:   # RLS: another workspace's rows are invisible
            self.assertEqual(c.execute("SELECT count(*) FROM twin.outbox").fetchone()[0], 0)
        with self.assertRaises(ValueError):
            with self.svc.twin.tx(self.ws) as c:
                outbox.enqueue(c, self.ws, "something.else", {})


if __name__ == "__main__":
    unittest.main()
