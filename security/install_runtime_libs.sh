#!/bin/sh
# Final-stage runtime library policy. Vendor packages are preferred; the local signed
# sqlite-libs backport is installed only while the vendor package is below the floor.
# Floors are minimums, never exact pins, so a newer vendor release cannot be downgraded
# and does not break the build.
set -eu
OPENSSL_FLOOR=3.5.10
SQLITE_FLOOR=3.54.1
SQLITE_BACKPORT=sqlite-libs-3.54.1-r100
BACKPORTS=${BACKPORTS:-/tmp/backports}
BACKPORT_KEYS=${BACKPORT_KEYS:-/tmp/backport-keys}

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

sqlite=$(installed_version sqlite-libs)
if [ -n "$sqlite" ] && at_least "$sqlite" "$SQLITE_FLOOR"; then
  echo "PASS: vendor sqlite-libs $sqlite >= $SQLITE_FLOOR; local backport not needed"
else
  echo "INFO: vendor sqlite-libs ${sqlite:-absent} is below $SQLITE_FLOOR; installing signed local backport"
  (cd "$BACKPORTS" && sha256sum -c SHA256SUMS)
  cp "$BACKPORT_KEYS"/*.rsa.pub /etc/apk/keys/
  apk add --no-cache "$BACKPORTS/$SQLITE_BACKPORT.apk"
  for key in "$BACKPORT_KEYS"/*.rsa.pub; do rm "/etc/apk/keys/${key##*/}"; done
  apk info -v | grep -Fx "$SQLITE_BACKPORT"
fi

# Verify what Python actually loads, with messages that name the failing condition.
python -c '
import re, shutil, sqlite3, ssl, sys
v = lambda s: tuple(int(x) for x in s.split("."))
# OPENSSL_VERSION_INFO encodes OpenSSL 3.x as (major, minor, 0, patch, status), e.g. 3.5.10 ->
# (3, 5, 0, 10, 0), so its first three fields never carry the patch level. Parse the version string.
m = re.match(r"OpenSSL (\d+\.\d+\.\d+)", ssl.OPENSSL_VERSION)
assert m, "unrecognized OpenSSL version string: " + ssl.OPENSSL_VERSION
assert v(m.group(1)) >= v(sys.argv[1]), "loaded " + ssl.OPENSSL_VERSION + " < " + sys.argv[1]
assert sqlite3.sqlite_version_info >= v(sys.argv[2]), "loaded SQLite " + sqlite3.sqlite_version + " < " + sys.argv[2]
assert shutil.which("sqlite3") is None, "sqlite3 CLI must not be installed"
print("PASS: loaded", ssl.OPENSSL_VERSION, "and SQLite", sqlite3.sqlite_version)
' "$OPENSSL_FLOOR" "$SQLITE_FLOOR"
