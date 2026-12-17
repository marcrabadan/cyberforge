#!/usr/bin/env bash
# Verify the built image, not just Python installed on the CI runner.
# The image ships no SQLite (REL-01, D-14), so the live checks run against a disposable PostgreSQL.
set -euo pipefail
cd "$(dirname "$0")/.."
image="${1:-cyberforge:ci}"
postgres_image="${CF_VERIFY_POSTGRES_IMAGE:-postgres:16}"
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"

# 1. Static runtime properties, with no network.
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint python "$image" -c '
import os, re, shutil, ssl, psycopg, cryptography, yaml
from cyberforge.api import app, TRAINING, TRAINING_ASSETS
assert all((TRAINING / asset).is_file() for asset in TRAINING_ASSETS)
assert os.getuid() == 10001
assert ssl.create_default_context().cert_store_stats()["x509_ca"] > 0
assert app.title
assert tuple(map(int, re.match(r"OpenSSL (\d+)\.(\d+)\.(\d+)", ssl.OPENSSL_VERSION).groups())) >= (3, 5, 10), ssl.OPENSSL_VERSION
try:
    import sqlite3  # noqa: F401
except ImportError:
    pass
else:
    raise AssertionError("sqlite3 is importable; the image must not ship SQLite")
assert shutil.which("sqlite3") is None
for root, dirs, files in os.walk("/"):
    if root.startswith(("/proc", "/sys", "/dev")):
        dirs[:] = []
        continue
    bad = [f for f in files if f.startswith(("libsqlite3", "_sqlite3"))]
    assert not bad, (root, bad)
print("PASS: non-root runtime, CA trust, PostgreSQL client, no SQLite", ssl.OPENSSL_VERSION)'

# 2. Without a database URL the service must refuse to start, with a clear reason.
set +e
refusal=$(timeout 60 docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid --env CYBERFORGE_TOKEN "$image" 2>&1)
status=$?
set -e
if [[ "$status" == 0 ]] || ! grep -q "set CYBERFORGE_DATABASE_URL" <<<"$refusal"; then
  echo "FAIL: the image started without CYBERFORGE_DATABASE_URL or gave no clear reason" >&2
  echo "$refusal" >&2
  exit 1
fi
echo "PASS: startup without CYBERFORGE_DATABASE_URL is refused with a clear reason"

# 3. Live smoke test against a disposable PostgreSQL on a private network.
net="cf-verify-$$"
password="$(python -c 'import secrets; print(secrets.token_hex(16))')"
pg="" cid=""
cleanup() {
  result=$?
  if [[ "$result" != 0 && -n "$cid" ]]; then docker logs "$cid" >&2 || true; fi
  [[ -n "$cid" ]] && docker rm -f "$cid" >/dev/null 2>&1
  [[ -n "$pg" ]] && docker rm -f "$pg" >/dev/null 2>&1
  docker network rm "$net" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker network create "$net" >/dev/null
pg=$(docker run -d --network "$net" --network-alias db --env POSTGRES_USER=cyberforge --env POSTGRES_DB=cyberforge --env POSTGRES_PASSWORD="$password" "$postgres_image")
# The temporary initialization server accepts socket connections before
# shutting down. Wait for the final TCP listener used by the app.
for i in $(seq 1 60); do
  if docker exec "$pg" pg_isready -h 127.0.0.1 -p 5432 -U cyberforge -d cyberforge >/dev/null 2>&1; then break; fi
  if [[ "$i" == 60 ]]; then
    echo "FAIL: PostgreSQL did not accept TCP connections within 60 probes" >&2
    docker logs "$pg" >&2 || true
    exit 1
  fi
  sleep 1
done
export CYBERFORGE_DATABASE_URL="postgresql://cyberforge:$password@db:5432/cyberforge"
cid=$(docker run -d --network "$net" --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid --publish 127.0.0.1::8000 --env CYBERFORGE_TOKEN --env CYBERFORGE_DATABASE_URL --env CYBERFORGE_LAB_MODE=local "$image")
address=$(docker port "$cid" 8000/tcp)
for i in $(seq 1 30); do
  if curl -fsS "http://$address/ready" >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS "http://$address/ready" >/dev/null
python scripts/smoke.py --url "http://$address"
