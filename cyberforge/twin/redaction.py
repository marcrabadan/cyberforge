"""Configuration redaction at import (ADR-0011, contract C15; E10).

Token: <<redacted:v1:{kind}:k{epoch}:{tag}>>, tag = unpadded RFC 4648 base32 of
HMAC-SHA256(K[workspace, epoch], "cf-redact-v1" 0x00 kind 0x00 secret)[0:16]. Secrets are never
normalized. Two tokens are comparable only within one workspace and one epoch.
"""
import base64
import hashlib
import hmac
import re

RULES = [
    ("enable-secret", re.compile(r"^(enable (?:secret|password) (?:\d+ )?)(\S+)$")),
    ("user-secret", re.compile(r"^(username \S+ (?:privilege \d+ )?(?:secret|password) (?:\d+ )?)(\S+)$")),
    ("snmp-community", re.compile(r"^(snmp-server community )(\S+)((?: \S+)*)$")),
    ("bgp-password", re.compile(r"^(\s*neighbor \S+ password )(\S+)$")),
    ("ospf-md5", re.compile(r"^(\s*ip ospf message-digest-key \d+ md5 )(\S+)$")),
    ("panos-secret", re.compile(r"^(set .* (?:phash|password|secret|pre-shared-key key|community) )(\S+)$")),
]
TOKEN = re.compile(r"<<redacted:v1:([a-z0-9-]{1,32}):k(0|[1-9][0-9]{0,9}):([A-Z2-7]{26})>>")


def workspace_key(master, workspace, epoch):
    """Derive K[workspace, epoch] from a master key held outside the database (D-12 custody)."""
    return hmac.new(master, f"cf-redact-key\x00{workspace}\x00{epoch}".encode(), hashlib.sha256).digest()


def token(key, kind, epoch, secret):
    mac = hmac.new(key, b"cf-redact-v1\x00" + kind.encode() + b"\x00" + secret, hashlib.sha256).digest()
    return f"<<redacted:v1:{kind}:k{epoch}:{base64.b32encode(mac[:16]).decode().rstrip('=')}>>"


def redact(text, key, epoch):
    """Return (redacted text, count). Lines are otherwise unchanged."""
    out, n = [], 0
    for line in text.splitlines():
        for kind, rx in RULES:
            m = rx.match(line)
            if m and not TOKEN.fullmatch(m.group(2)):
                line = m.group(1) + token(key, kind, epoch, m.group(2).encode()) + (m.group(3) if m.lastindex and m.lastindex >= 3 else "")
                n += 1
                break
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else ""), n


def compare(t1, t2):
    a, b = TOKEN.fullmatch(t1), TOKEN.fullmatch(t2)
    if not a or not b:
        raise ValueError("not a redaction token")
    if a.group(1) != b.group(1) or a.group(2) != b.group(2):
        return "INCOMPARABLE"
    return "EQUAL" if a.group(3) == b.group(3) else "DIFFERENT"
