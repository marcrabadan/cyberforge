"""Redaction key custody for configuration ingest (Track O-2; ADR-0011; AC-2.7, AC-2.11 – AC-2.15).

* Each (workspace, epoch) has a random 256-bit redaction key. Only its AES-256-GCM wrapping under the redaction KEK
  is stored (``twin.redaction_key``); the associated data binds workspace and epoch, so a wrapped key cannot be
  moved to another workspace or epoch.
* The KEK lives outside the database, in a file only the ingest worker mounts (``CYBERFORGE_REDACTION_KEK_FILE``).
  The API process neither imports this module nor has that variable; ``Custody`` refuses to start without the
  file and refuses a KEK equal to the data KEK (``CYBERFORGE_DATA_KEK_FILE``) when one is configured.
* Every unwrap writes an audit row with workspace, epoch and job.
* ``rotate`` starts epoch k+1; new imports use it. Tokens of different epochs are never compared: the secret
  equality check answers UNKNOWN with reason ``different redaction epochs``.
* ``destroy`` (workspace deletion) erases every wrapped key of the workspace; afterwards no token of that
  workspace can be re-linked to a secret, because no key exists for any of its epochs.
"""
import os
import uuid

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .twin import redaction

SCHEMA = """
CREATE TABLE IF NOT EXISTS twin.redaction_key(workspace text NOT NULL, epoch int NOT NULL, wrapped bytea, nonce bytea,
  destroyed_at timestamptz, created_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(workspace, epoch));
"""


class KeyUnavailable(Exception):
    pass


def migrate(owner_dsn, app_role="cf_twin_app"):
    import psycopg
    with psycopg.connect(owner_dsn, autocommit=True) as c:
        c.execute(SCHEMA)
        c.execute(f"GRANT SELECT, INSERT ON twin.redaction_key TO {app_role}")
        c.execute(f"REVOKE UPDATE, DELETE ON twin.redaction_key FROM {app_role}")
        c.execute("ALTER TABLE twin.redaction_key ENABLE ROW LEVEL SECURITY")
        c.execute("ALTER TABLE twin.redaction_key FORCE ROW LEVEL SECURITY")
        c.execute("DROP POLICY IF EXISTS ws ON twin.redaction_key")
        c.execute("CREATE POLICY ws ON twin.redaction_key USING (workspace = current_setting('cf.workspace', true)) "
                  "WITH CHECK (workspace = current_setting('cf.workspace', true))")


def _read_key_file(var):
    path = os.environ.get(var)
    if not path:
        return None
    with open(path, "rb") as f:
        raw = f.read()
    if len(raw) == 32:
        return raw   # raw key bytes, kept exactly: whitespace bytes are valid key material
    text = raw.strip()
    try:
        key = bytes.fromhex(text.decode("ascii")) if len(text) == 64 else None
    except ValueError:
        key = None
    if key is None:
        raise KeyUnavailable(var + " must hold a 256-bit key (32 raw bytes or 64 hex digits)")
    return key


class Custody:
    def __init__(self, twin):
        kek = _read_key_file("CYBERFORGE_REDACTION_KEK_FILE")
        if kek is None:
            raise KeyUnavailable("no redaction KEK in this process (only the ingest worker mounts it)")
        data = _read_key_file("CYBERFORGE_DATA_KEK_FILE")
        if data is not None and data == kek:
            raise KeyUnavailable("the redaction KEK must differ from the data KEK")
        self._aead, self.twin = AESGCM(kek), twin

    @staticmethod
    def _aad(ws, epoch):
        return ("cf-redaction-key\x00" + ws + "\x00" + str(epoch)).encode()

    def current_epoch(self, ws):
        with self.twin.tx(ws) as c:
            row = c.execute("SELECT max(epoch) FROM twin.redaction_key WHERE workspace=%s", (ws,)).fetchone()
        return row[0]

    def rotate(self, ws):
        """Create the next epoch's key (epoch 1 for a new workspace). Returns the epoch."""
        return self._create(ws, rotate=True)

    def _initial_epoch(self, ws):
        """The workspace's current epoch, creating epoch 1 only if, under the lock, there is still none: two first
        uses at once share epoch 1 instead of one of them advancing the epoch."""
        return self._create(ws, rotate=False)

    def _create(self, ws, rotate):
        key, nonce = os.urandom(32), os.urandom(12)
        with self.twin.tx(ws) as c:
            c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("redaction:" + ws,))
            current = c.execute("SELECT max(epoch) FROM twin.redaction_key WHERE workspace=%s", (ws,)).fetchone()[0]
            if current is not None and not rotate:
                return current
            epoch = (current or 0) + 1
            c.execute("INSERT INTO twin.redaction_key(workspace, epoch, wrapped, nonce) VALUES (%s,%s,%s,%s)",
                      (ws, epoch, self._aead.encrypt(nonce, key, self._aad(ws, epoch)), nonce))
        return epoch

    def _unwrap(self, ws, epoch, job):
        with self.twin.tx(ws) as c:
            row = c.execute("SELECT wrapped, nonce, destroyed_at FROM twin.redaction_key WHERE workspace=%s AND epoch=%s", (ws, epoch)).fetchone()
            if row is None or row[0] is None or row[2] is not None:
                raise KeyUnavailable("no redaction key for this workspace and epoch")
            key = self._aead.decrypt(bytes(row[1]), bytes(row[0]), self._aad(ws, epoch))
            c.execute("INSERT INTO twin.audit(workspace, actor, action, detail, run) VALUES (%s,%s,%s,%s,%s)",
                      (ws, "ingest-worker", "redaction.unwrap:ok", '{"epoch": ' + str(int(epoch)) + "}", str(job)))
        return key

    def redact(self, ws, text, job):
        """Redact one configuration with the workspace's current epoch key. Returns (text, count, epoch)."""
        epoch = self.current_epoch(ws) or self._initial_epoch(ws)
        out, n = redaction.redact(text, self._unwrap(ws, epoch, job), epoch)
        return out, n, epoch

    def key_for_test(self, ws, epoch):
        """The unwrapped key, for the dictionary-resistance positive control only (audited like any unwrap)."""
        return self._unwrap(ws, epoch, "positive-control-" + uuid.uuid4().hex[:8])


def destroy(admin, ws):
    """Crypto-shredding at workspace deletion, through the migration identity: erase every wrapped key."""
    admin.execute("UPDATE twin.redaction_key SET wrapped=NULL, nonce=NULL, destroyed_at=clock_timestamp() WHERE workspace=%s", (ws,))


def secret_equality(t1, t2):
    """Compare two redaction tokens. Tokens of different epochs (or kinds) are never compared."""
    a, b = redaction.TOKEN.fullmatch(t1), redaction.TOKEN.fullmatch(t2)
    if not a or not b:
        raise ValueError("not a redaction token")
    if a.group(2) != b.group(2):
        return {"verdict": "UNKNOWN", "reason": "different redaction epochs"}
    if a.group(1) != b.group(1):
        return {"verdict": "UNKNOWN", "reason": "different secret kinds"}
    return {"verdict": "EQUAL" if a.group(3) == b.group(3) else "DIFFERENT"}
