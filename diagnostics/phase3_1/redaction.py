"""SEC-04 reference model: canonical redaction token format `cf-redact-v1`, two independent
implementations and a strict parser (SECURITY_AND_ISOLATION §4 and ADR-0011 as corrected in
Project Phase 3.1).

Normative grammar (ABNF-like):
    token   = "<<redacted:" "v1" ":" kind ":k" epoch ":" tag ">>"
    kind    = 1*32( %x61-7A / DIGIT / "-" )        ; lower-case ASCII
    epoch   = "0" / ( %x31-39 *9DIGIT )            ; decimal, no leading zero, <= 4294967295
    tag     = 26( %x41-5A / "2"-"7" )              ; RFC 4648 base32 alphabet, upper case
  MAC input = "cf-redact-v1" 0x00 kind 0x00 secret ; secret = exact bytes after vendor de-quoting
  key       = 32 bytes, K_redact[workspace, epoch]
  tag       = base32( HMAC-SHA256(key, MAC input)[0:16] ) with the six "=" padding chars removed
  The 26th character carries 3 data bits and 2 zero bits, so it must be one of A E I M Q U Y 4;
  any other final character is non-canonical and rejected.
  Secrets are never normalized in v1 (no trimming, case folding or Unicode normalization).
"""
import base64
import hashlib
import hmac
import re

DOMAIN = b"cf-redact-v1"
TOKEN_RE = re.compile(r"^<<redacted:(v[0-9]+):([a-z0-9-]{1,32}):k(0|[1-9][0-9]{0,9}):([A-Z2-7]{26})>>$")
CANONICAL_LAST = set("AEIMQUY4")


def _check(key, kind, epoch, secret):
    if len(key) != 32:
        raise ValueError("key must be 32 bytes")
    if not re.fullmatch(r"[a-z0-9-]{1,32}", kind):
        raise ValueError("invalid kind")
    if not (0 <= epoch <= 0xFFFFFFFF):
        raise ValueError("invalid epoch")
    if not isinstance(secret, bytes) or not secret:
        raise ValueError("secret must be non-empty bytes")


def token_a(key, kind, epoch, secret):
    """Implementation A: standard library hmac and base64."""
    _check(key, kind, epoch, secret)
    mac = hmac.new(key, DOMAIN + b"\x00" + kind.encode() + b"\x00" + secret, hashlib.sha256).digest()
    tag = base64.b32encode(mac[:16]).decode().rstrip("=")
    return f"<<redacted:v1:{kind}:k{epoch}:{tag}>>"


_ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def token_b(key, kind, epoch, secret):
    """Implementation B: HMAC built from the RFC 2104 construction and a hand-written base32."""
    _check(key, kind, epoch, secret)
    block = 64
    k = key.ljust(block, b"\x00")
    inner = hashlib.sha256(bytes(x ^ 0x36 for x in k) + b"".join([DOMAIN, b"\x00", kind.encode("ascii"), b"\x00", secret])).digest()
    mac = hashlib.sha256(bytes(x ^ 0x5C for x in k) + inner).digest()
    n, bits, out = int.from_bytes(mac[:16], "big"), 128, []
    n <<= 2                                   # pad 128 bits to 130 = 26 * 5
    for i in range(26):
        out.append(_ALPHA[(n >> (5 * (25 - i))) & 31])
    return "<<redacted:v1:" + kind + ":k" + str(epoch) + ":" + "".join(out) + ">>"


def parse(token):
    m = TOKEN_RE.match(token)
    if not m:
        raise ValueError("not a redaction token")
    version, kind, epoch, tag = m.groups()
    if version != "v1":
        raise ValueError("unknown token format version " + version)
    if int(epoch) > 0xFFFFFFFF:
        raise ValueError("epoch out of range")
    if tag[-1] not in CANONICAL_LAST:
        raise ValueError("non-canonical final base32 character")
    return {"version": version, "kind": kind, "epoch": int(epoch), "tag": tag}


def compare(t1, t2):
    """Equality of two tokens taken from ONE workspace: EQUAL, DIFFERENT or INCOMPARABLE."""
    try:
        a, b = parse(t1), parse(t2)
    except ValueError:
        return "INCOMPARABLE"
    if (a["version"], a["kind"], a["epoch"]) != (b["version"], b["kind"], b["epoch"]):
        return "INCOMPARABLE"
    return "EQUAL" if a["tag"] == b["tag"] else "DIFFERENT"
