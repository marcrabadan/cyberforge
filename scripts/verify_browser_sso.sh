#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "${CI:-}" = true ]] || { echo "Disposable CI environment only" >&2; exit 2; }
tmp=$(mktemp -d)
container="cf-browser-idp-$$"
pid=""
cleanup() {
  result=$?
  if [[ "$result" != 0 ]]; then
    docker logs --tail 100 "$container" >&2 || true
  fi
  if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi
  docker rm -f "$container" >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=127.0.0.1' -addext 'subjectAltName=IP:127.0.0.1' -keyout "$tmp/key.pem" -out "$tmp/cert.pem" >/dev/null 2>&1
chmod 755 "$tmp"
chmod 644 "$tmp/key.pem" "$tmp/cert.pem"
docker run -d --name "$container" -p 127.0.0.1:18443:8443 \
  -v "$tmp:/tls:ro" -v "$PWD/labs/protocols/browser-realm.json:/opt/keycloak/data/import/browser-training-realm.json:ro" \
  quay.io/keycloak/keycloak:26.8.2 start --db=dev-file --cache=local --import-realm --http-enabled=false \
  --https-certificate-file=/tls/cert.pem --https-certificate-key-file=/tls/key.pem \
  --hostname=https://127.0.0.1:18443 >/dev/null
export SSL_CERT_FILE="$tmp/cert.pem"
export CYBERFORGE_OIDC_ISSUER=https://127.0.0.1:18443/realms/browser-training
export CYBERFORGE_OIDC_AUDIENCE=cyberforge-browser
export CYBERFORGE_OIDC_JWKS_URL="$CYBERFORGE_OIDC_ISSUER/protocol/openid-connect/certs"
export CYBERFORGE_BROWSER_CLIENT_ID=cyberforge-browser
export CYBERFORGE_BROKER_PROVIDERS_JSON='[{"alias":"google","label":"Google"},{"alias":"github","label":"GitHub"}]'
export CYBERFORGE_BROWSER_AUTH_URL="$CYBERFORGE_OIDC_ISSUER/protocol/openid-connect/auth"
export CYBERFORGE_BROWSER_TOKEN_URL="$CYBERFORGE_OIDC_ISSUER/protocol/openid-connect/token"
export CYBERFORGE_BROWSER_REVOKE_URL="$CYBERFORGE_OIDC_ISSUER/protocol/openid-connect/revoke"
export CYBERFORGE_BROWSER_REDIRECT=http://127.0.0.1:8000/
export CYBERFORGE_DB="$tmp/browser.db" CYBERFORGE_ENV=development CYBERFORGE_LAB_MODE=local
for i in $(seq 1 90); do
  if [[ "$(docker inspect -f '{{.State.Running}}' "$container")" != true ]]; then echo "Keycloak exited before readiness" >&2; exit 1; fi
  if curl -fsS --cacert "$SSL_CERT_FILE" "$CYBERFORGE_OIDC_ISSUER/.well-known/openid-configuration" >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -fsS --cacert "$SSL_CERT_FILE" "$CYBERFORGE_OIDC_ISSUER/.well-known/openid-configuration" >/dev/null
uvicorn cyberforge.api:app --host 127.0.0.1 --port 8000 --no-access-log > "$tmp/api.log" 2>&1 &
pid=$!
for i in $(seq 1 30); do if curl -fsS http://127.0.0.1:8000/ready >/dev/null 2>&1; then break; fi; sleep 1; done
python scripts/browser_sso_e2e.py
