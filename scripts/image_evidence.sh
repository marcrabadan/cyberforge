#!/usr/bin/env bash
# Digest-bound release evidence for D-14 / REL-01 (Project Phase 3.1).
#
# Records, for exactly the image the CI scanner is about to scan: the local image ID, platform,
# installed APK inventory, and every SQLite package, shared object, module or executable left in
# the filesystem. Since the SQLite removal the image must contain none; any SQLite shared object
# found is also scanned for the CLI recovery-extension markers that CVE-2026-119586 concerns. It
# never changes the scan gate and never suppresses a finding. It fails (exit 1) if any SQLite
# package, library, Python module or executable is present.
#
# Usage: scripts/image_evidence.sh IMAGE [OUTPUT_FILE]
set -euo pipefail
image="${1:?image}"
out="${2:-image-evidence.txt}"
{
  echo "# CyberForge image evidence"
  echo "image_ref: $image"
  echo "image_id: $(docker image inspect --format '{{.Id}}' "$image")"
  echo "repo_digests: $(docker image inspect --format '{{json .RepoDigests}}' "$image")"
  echo "platform: $(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image")"
  echo "created: $(docker image inspect --format '{{.Created}}' "$image")"
  docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user 0 --entrypoint sh "$image" -c '
      set -eu
      echo "## apk info -v (installed packages)"
      apk info -v 2>/dev/null | sort
      echo "## SQLite packages (must be none)"
      apk info -v 2>/dev/null | grep -i sqlite || echo "none"
      python - <<"PY"
import hashlib, os, sys
markers = [b"sqlite_dbdata", b"recover_methods", b"CREATE TABLE recovery.", b"lost_and_found"]
try:
    import sqlite3
    print("## python sqlite3 module: PRESENT", sqlite3.sqlite_version)
    present = True
except ImportError:
    print("## python sqlite3 module: absent")
    present = False
objects = []
for root, dirs, files in os.walk("/"):
    if root.startswith(("/proc", "/sys", "/dev")):
        dirs[:] = []
        continue
    for name in files:
        if "sqlite" in name.lower():
            p = os.path.join(root, name)
            if os.path.islink(p):
                print("symlink", p, "->", os.readlink(p))
                objects.append(p)
                continue
            data = open(p, "rb").read()
            found = [m.decode() for m in markers if m in data]
            print("file", p, "sha256=" + hashlib.sha256(data).hexdigest(), "size=%d" % len(data),
                  "recover_markers=" + (",".join(found) or "none"))
            objects.append(p)
if present or objects:
    print("FAIL: SQLite is still shipped:", objects)
    sys.exit(1)
print("PASS: no SQLite module, library or file in the image")
PY
      apk info -v 2>/dev/null | grep -qi sqlite && { echo "FAIL: SQLite package installed"; exit 1; }
      test -z "$(find / -xdev \( -path /proc -o -path /sys \) -prune -o -type f -name sqlite3 -print)" \
        || { echo "FAIL: sqlite3 executable present"; exit 1; }
      echo "PASS: no SQLite package and no sqlite3 executable in the image"
    '
} | tee "$out"
