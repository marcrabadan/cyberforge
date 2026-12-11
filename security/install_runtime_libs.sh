#!/bin/sh
# Final-stage runtime library policy (bind-mounted at build time, not copied into the image).
#  * OpenSSL comes from vendor packages, at or above a minimum version (never an exact pin).
#  * SQLite is NOT shipped (REL-01, D-14). The production image uses PostgreSQL only. Python's
#    runtime-dependency virtual package is re-declared without libsqlite3, which removes
#    sqlite-libs through the package manager (so the package database stays accurate for SBOM
#    and scanners), and the CPython sqlite3 module and its extension are removed.
set -eu
OPENSSL_FLOOR=3.5.10
PYLIB=$(python -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')
DYNLOAD=$(python -c 'import sysconfig; print(sysconfig.get_path("platstdlib"))')/lib-dynload

installed_version() {  # upstream version of an installed package, e.g. 3.5.10
  apk info -v 2>/dev/null | sed -n "s/^$1-\([0-9][0-9.]*\)-r[0-9][0-9]*\$/\1/p" | head -n 1
}
at_least() {  # numeric dotted-version comparison: $1 >= $2
  python -c 'import sys; v=lambda s: tuple(int(x) for x in s.split(".")); sys.exit(0 if v(sys.argv[1]) >= v(sys.argv[2]) else 1)' "$1" "$2"
}

openssl=$(installed_version libcrypto3)
test -n "$openssl" || { echo "FAIL: vendor libcrypto3 not installed" >&2; exit 1; }
at_least "$openssl" "$OPENSSL_FLOOR" || { echo "FAIL: vendor OpenSSL $openssl is below floor $OPENSSL_FLOOR" >&2; exit 1; }
if apk info -v | grep -Eq '^(libcrypto3|libssl3)-.*-r100$'; then
  echo "FAIL: a local OpenSSL backport is installed; vendor packages are required" >&2; exit 1
fi
echo "PASS: vendor OpenSSL $openssl >= $OPENSSL_FLOOR"

# Remove SQLite.
if apk info -e .python-rundeps >/dev/null 2>&1; then
  deps=$(apk info -R .python-rundeps 2>/dev/null | grep '^so:' | grep -v '^so:libsqlite3\.' || true)
  test -n "$deps" || { echo "FAIL: could not read .python-rundeps dependencies" >&2; exit 1; }
  # shellcheck disable=SC2086
  apk add --no-network --no-cache --virtual .python-rundeps $deps
fi
if apk info -e sqlite-libs >/dev/null 2>&1; then
  apk del --no-network --no-cache sqlite-libs
fi
rm -f "$DYNLOAD"/_sqlite3*.so
rm -rf "$PYLIB/sqlite3"

# Verify what is shipped and what Python loads, with messages that name the failing condition.
if apk info -v 2>/dev/null | grep -qi sqlite; then
  echo "FAIL: a SQLite package is still installed" >&2; apk info -v | grep -i sqlite >&2; exit 1
fi
found=$(find / -xdev \( -path /proc -o -path /sys \) -prune -o \( -name 'libsqlite3*' -o -name '_sqlite3*' -o -name sqlite3 \) -print)
test -z "$found" || { echo "FAIL: SQLite files remain: $found" >&2; exit 1; }
python -c '
import re, ssl, sys
v = lambda s: tuple(int(x) for x in s.split("."))
# OPENSSL_VERSION_INFO encodes OpenSSL 3.x as (major, minor, 0, patch, status), so parse the string.
m = re.match(r"OpenSSL (\d+\.\d+\.\d+)", ssl.OPENSSL_VERSION)
assert m, "unrecognized OpenSSL version string: " + ssl.OPENSSL_VERSION
assert v(m.group(1)) >= v(sys.argv[1]), "loaded " + ssl.OPENSSL_VERSION + " < " + sys.argv[1]
try:
    import sqlite3  # noqa: F401
except ImportError:
    pass
else:
    raise AssertionError("sqlite3 is importable; the image must not ship SQLite")
import ctypes, lzma, bz2, zlib, uuid, readline  # the remaining runtime dependencies still load
print("PASS: loaded", ssl.OPENSSL_VERSION, "and no SQLite")
' "$OPENSSL_FLOOR"
