"""Signed webhooks for validation and change events, from a transactional outbox (AC-1.26, FR-083).

Events
* ``validation.completed``: a run was sealed (COMPLETED, CANCELLED or FAILED), with its aggregate and exit code.
* ``invariant.violated``: a sealed run's ``invariants`` check failed; carries the witness.
* ``change.state_changed``: a change moved between lifecycle states (materialized, validating, approved,
  risk_accepted, recorded).

Every event carries the run, revision and manifest IDs of the envelope it is about, so a receiver can fetch the
sealed record. An event is written in the same transaction as the state change it reports: a rolled-back seal or
decision never produces one, and a committed one always does. Events are enqueued only for a workspace whose tenant
has a webhook endpoint (``CYBERFORGE_WEBHOOKS_JSON``: per tenant, an approved HTTPS URL and a signing secret).

Delivery (``deliver_once``) is at least once:
* A deliverer claims the oldest due event with ``FOR UPDATE SKIP LOCKED`` and takes a lease (a token and an expiry).
  Two deliverers never hold one event at a time; an event whose deliverer died is claimable again when its lease
  expires.
* Settlement is fenced by the lease token: a deliverer whose lease was taken over cannot settle the event.
* A 2xx answer settles it as ``sent``; anything else is retried with exponential backoff (1, 2, 4, 8 minutes ...,
  capped at 4 hours) up to ``MAX_ATTEMPTS``, then ``failed``.
* The body is signed with HMAC-SHA256 over ``<timestamp>.<body>`` (``X-CyberForge-Signature: sha256=<hex>``); the
  event id is in ``X-CyberForge-Event`` so a receiver can drop duplicates. ``verify`` is the receiver's check.
"""
import hashlib
import hmac
import json
import ssl
import uuid
from datetime import datetime, timedelta, timezone
from urllib.request import ProxyHandler, Request, build_opener, HTTPSHandler

from .canon import canon

SCHEMA = "cyberforge/event/v2"
TYPES = ("validation.completed", "invariant.violated", "change.state_changed")
MAX_ATTEMPTS = 6
LEASE_S = 60
TOLERANCE_S = 300


def _endpoint(c, ws):
    from .. import webhooks
    row = c.execute("SELECT tenant FROM twin.workspace WHERE id=%s", (ws,)).fetchone()
    return webhooks.configuration().get(row[0]) if row else None


def enqueue(c, ws, kind, data):
    """Write one event inside the caller's transaction ``c`` (a workspace transaction). Returns its id, or None when
    the tenant has no endpoint."""
    if kind not in TYPES:
        raise ValueError(kind)
    if not _endpoint(c, ws):
        return None
    eid = uuid.uuid4()
    c.execute("INSERT INTO twin.outbox(workspace, id, type, data) VALUES (%s,%s,%s,%s::jsonb)", (ws, eid, kind, canon(data)))
    return str(eid)


def sealed_events(c, ws, run, sealed, results):
    """The events of a run seal, enqueued in the seal's transaction (``twin.worker.terminal``)."""
    env = c.execute("SELECT envelope FROM twin.run_envelope WHERE workspace=%s AND run=%s", (ws, run)).fetchone()
    if env is None:
        return
    env = env[0]
    ids = {"run": str(run), "revision": env["revision_id"], "manifest_id": env["manifest_id"],
           "baseline_revision": env["baseline_revision_id"], "baseline_manifest_id": env["baseline_manifest_id"]}
    enqueue(c, ws, "validation.completed", {**ids, "state": sealed["state"], "aggregate": sealed["aggregate"],
                                           "exit_code": sealed["exit_code"], "profile": env["profile"]})
    inv = results.get("invariants")
    if inv and inv["verdict"] == "FAIL":
        enqueue(c, ws, "invariant.violated", {**ids, "check": "invariants", "witness": inv["witness"]})


def body(row):
    eid, kind, data, seq, created, ws = row
    return {"schema": SCHEMA, "id": str(eid), "type": kind, "workspace": ws, "sequence": seq, "created": created.isoformat(), "data": data}


def sign(secret, timestamp, raw):
    return "sha256=" + hmac.new(secret.encode(), str(timestamp).encode() + b"." + raw, hashlib.sha256).hexdigest()


def verify(secret, headers, raw, now=None, tolerance=TOLERANCE_S):
    """The receiver's check: a valid signature over this body with a timestamp within ``tolerance`` seconds."""
    try:
        ts = int(headers["X-CyberForge-Timestamp"])
        given = headers["X-CyberForge-Signature"]
    except (KeyError, TypeError, ValueError):
        return False
    now = int((now or datetime.now(timezone.utc)).timestamp())
    return abs(now - ts) <= tolerance and hmac.compare_digest(given, sign(secret, ts, raw))


def post(url, raw, headers, *, timeout=5, context=None):
    """POST without proxies or redirects. True for a 2xx answer."""
    from ..mentor import NoRedirect
    req = Request(url, data=raw, headers=headers, method="POST")
    handlers = [ProxyHandler({}), NoRedirect()] + ([HTTPSHandler(context=context)] if context else [])
    try:
        with build_opener(*handlers).open(req, timeout=timeout) as r:
            return 200 <= r.status < 300
    except (OSError, ValueError, ssl.SSLError):
        return False


def _backoff(attempts):
    return timedelta(minutes=min(240, 2 ** (attempts - 1)))


def claim(twin, ws, *, now=None, lease_s=LEASE_S):
    """Lease the oldest due event. Returns (row, lease) or None. Exhausted events are settled ``failed``."""
    now = now or datetime.now(timezone.utc)
    with twin.tx(ws) as c:
        while True:
            r = c.execute("SELECT id, type, data, seq, created_at, workspace, attempts FROM twin.outbox WHERE workspace=%s AND "
                          "((status='pending' AND next_at<=%s) OR (status='sending' AND lease_until<=%s)) "
                          "ORDER BY seq LIMIT 1 FOR UPDATE SKIP LOCKED", (ws, now, now)).fetchone()
            if r is None:
                return None
            if r[6] >= MAX_ATTEMPTS:
                c.execute("UPDATE twin.outbox SET status='failed', lease=NULL, lease_until=NULL WHERE workspace=%s AND id=%s", (ws, r[0]))
                continue
            lease = uuid.uuid4()
            c.execute("UPDATE twin.outbox SET status='sending', attempts=attempts+1, lease=%s, lease_until=%s WHERE workspace=%s AND id=%s",
                      (lease, now + timedelta(seconds=lease_s), ws, r[0]))
            return {"row": r[:6], "attempt": r[6] + 1}, lease


def settle(twin, ws, eid, lease, ok, attempt, *, now=None, error=None):
    """Fenced by the lease: returns the new status, or None when the lease was lost."""
    now = now or datetime.now(timezone.utc)
    if ok:
        status, nxt = "sent", None
    elif attempt >= MAX_ATTEMPTS:
        status, nxt = "failed", None
    else:
        status, nxt = "pending", now + _backoff(attempt)
    with twin.tx(ws) as c:
        r = c.execute("UPDATE twin.outbox SET status=%s, next_at=coalesce(%s, next_at), lease=NULL, lease_until=NULL, last_error=%s, "
                      "delivered_at=CASE WHEN %s THEN %s ELSE delivered_at END "
                      "WHERE workspace=%s AND id=%s AND lease=%s AND status='sending' RETURNING status",
                      (status, nxt, None if ok else (error or "non-2xx or unreachable")[:200], ok, now, ws, uuid.UUID(eid), lease)).fetchone()
    return r[0] if r else None


def deliver_once(twin, ws, *, now=None, transport=post, lease_s=LEASE_S, after_send=None):
    """Deliver one due event. Returns {"event", "attempt", "status"} or None when nothing is due.

    ``after_send`` is a test hook, called between the POST and the settlement (a deliverer that stalls there loses
    its lease to another deliverer once it expires)."""
    from .. import webhooks
    got = claim(twin, ws, now=now, lease_s=lease_s)
    if got is None:
        return None
    job, lease = got
    event = body(job["row"])
    with twin.tx(ws) as c:
        endpoint = _endpoint(c, ws)
    ok = False
    if endpoint:
        raw = json.dumps(event, separators=(",", ":"), sort_keys=True).encode()
        ts = int(datetime.now(timezone.utc).timestamp())
        headers = {"Content-Type": "application/json", "X-CyberForge-Event": event["id"], "X-CyberForge-Timestamp": str(ts),
                   "X-CyberForge-Signature": sign(endpoint["secret"], ts, raw), "X-CyberForge-Attempt": str(job["attempt"])}
        ok = bool(transport(endpoint["url"], raw, headers))
    if after_send:
        after_send()
    status = settle(twin, ws, event["id"], lease, ok, job["attempt"], now=now,
                    error=None if endpoint else "no endpoint configured for the tenant")
    return {"event": event["id"], "type": event["type"], "attempt": job["attempt"], "status": status}


def drain(twin, ws, **kw):
    out = []
    while (r := deliver_once(twin, ws, **kw)) is not None:
        out.append(r)
    return out


def due_workspaces(twin, *, now=None, limit=100):
    """Workspaces with an event due now (``twin.outbox_due``, ids only)."""
    now = now or datetime.now(timezone.utc)
    with twin.pool.connection() as c:
        return [r[0] for r in c.execute("SELECT twin.outbox_due(%s, %s)", (now, limit)).fetchall()]


def deliver_due(twin, *, now=None, budget=20, **kw):
    """One scheduler pass: deliver up to ``budget`` due events across workspaces, oldest workspace first. Returns
    (delivered, failures); a failing workspace does not stop the others."""
    delivered = failures = 0
    for ws in due_workspaces(twin, now=now):
        while delivered < budget:
            try:
                r = deliver_once(twin, ws, now=now, **kw)
            except Exception:
                import logging
                logging.exception("Webhook outbox delivery failed")
                failures += 1
                break
            if r is None:
                break
            delivered += 1
        if delivered >= budget:
            break
    return delivered, failures


def events(twin, ws):
    """Every outbox row of the workspace, oldest first (operator view and tests)."""
    with twin.tx(ws) as c:
        rows = c.execute("SELECT id, type, data, status, attempts, seq FROM twin.outbox WHERE workspace=%s ORDER BY seq", (ws,)).fetchall()
    return [{"id": str(r[0]), "type": r[1], "data": r[2], "status": r[3], "attempts": r[4], "sequence": r[5]} for r in rows]
