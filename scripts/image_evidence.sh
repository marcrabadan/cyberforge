#!/usr/bin/env bash
# Digest-bound release evidence for D-14 / REL-01 (Project Phase 3.1).
#
# Records, for exactly the image the CI scanner is about to scan: the local image ID, platform,
# installed APK inventory, the files of sqlite-libs, the shared SQLite objects anywhere in the
# filesystem (including Python wheels), and whether any of them contains the SQLite CLI recovery
# extension that CVE-2026-119586 concerns. It never changes the scan gate and never suppresses a
# finding. It fails (exit 1) if a sqlite3 executable is present, or if a shipped SQLite shared
# library contains recovery-extension markers, because either would invalidate the evidence
# recorded in docs/reviews/phase-3-remediation/VERIFICATION_EVIDENCE.md.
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
      echo "## apk info -L sqlite-libs"
      apk info -L sqlite-libs 2>/dev/null | sed "/^$/d"
      echo "## sqlite3 executables anywhere (must be none)"
      find / -xdev \( -path /proc -o -path /sys \) -prune -o -type f -name sqlite3 -print
      echo "## python _sqlite3 linkage"
      mod=$(python -c "import _sqlite3; print(_sqlite3.__file__)")
      echo "$mod"
      ldd "$mod" 2>/dev/null | grep -F libsqlite3 || echo "no dynamic libsqlite3 dependency"
      python - <<"PY"
import hashlib, os, sqlite3, sys
# Recovery-extension markers present in the vendor sqlite3 CLI (shell.c) and absent from the
# vendor libsqlite3 (sqlite3.c) for 3.54.1; see VERIFICATION_EVIDENCE.md, REL-01.
markers = [b"sqlite_dbdata", b"recover_methods", b"CREATE TABLE recovery.", b"lost_and_found"]
print("## loaded SQLite", sqlite3.sqlite_version)
hits = []
for root, dirs, files in os.walk("/"):
    if root.startswith(("/proc", "/sys", "/dev")):
        dirs[:] = []
        continue
    for name in files:
        if "sqlite" in name.lower() and (".so" in name or name.endswith(".a")):
            p = os.path.join(root, name)
            if os.path.islink(p):
                print("symlink", p, "->", os.readlink(p))
                continue
            data = open(p, "rb").read()
            found = [m.decode() for m in markers if m in data]
            print("object", p, "sha256=" + hashlib.sha256(data).hexdigest(), "size=%d" % len(data),
                  "recover_markers=" + (",".join(found) or "none"))
            if found:
                hits.append(p)
if hits:
    print("FAIL: recovery-extension markers in shipped SQLite objects:", hits)
    sys.exit(1)
print("PASS: no shipped SQLite shared object contains the recovery-extension markers")
PY
      test -z "$(find / -xdev \( -path /proc -o -path /sys \) -prune -o -type f -name sqlite3 -print)" \
        || { echo "FAIL: sqlite3 executable present"; exit 1; }
      echo "PASS: no sqlite3 executable in the image"
    '
} | tee "$out"
