#!/usr/bin/env bash
# Verify the built image, not just Python installed on the CI runner.
set -euo pipefail
cd "$(dirname "$0")/.."
image="${1:-cyberforge:ci}"
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint python "$image" -c 'import os, ssl, sqlite3, psycopg, cryptography, yaml; from cyberforge.api import app; assert os.getuid()==10001; assert ssl.create_default_context().cert_store_stats()["x509_ca"]>0; assert sqlite3.connect(":memory:").execute("select 1").fetchone()==(1,); assert app.title; assert sqlite3.sqlite_version_info >= (3,54,1); import re; assert tuple(map(int, re.match(r"OpenSSL (\d+)\.(\d+)\.(\d+)", ssl.OPENSSL_VERSION).groups())) >= (3,5,10), ssl.OPENSSL_VERSION; import shutil; assert shutil.which("sqlite3") is None; print("PASS: non-root runtime, CA trust, SQLite and PostgreSQL imports",ssl.OPENSSL_VERSION,sqlite3.sqlite_version)'
cid=$(docker run -d --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /data:rw,uid=10001,gid=10001,mode=0700 --tmpfs /tmp:rw,noexec,nosuid --publish 127.0.0.1::8000 --env CYBERFORGE_TOKEN --env CYBERFORGE_LAB_MODE=local "$image")
cleanup() {
  result=$?
  if [[ "$result" != 0 ]]; then docker logs "$cid" >&2 || true; fi
  docker rm -f "$cid" >/dev/null
}
trap cleanup EXIT
address=$(docker port "$cid" 8000/tcp)
for i in $(seq 1 30); do
  if curl -fsS "http://$address/ready" >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS "http://$address/ready" >/dev/null
python scripts/smoke.py --url "http://$address"
