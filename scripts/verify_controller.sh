#!/usr/bin/env bash
# Runs only on the dedicated disposable CI k3d cluster.
set -euo pipefail
cd "$(dirname "$0")/.."
context=k3d-cf-validation
[[ "${CI:-}" = true && "$(kubectl config current-context)" = "$context" ]] || { echo "Disposable CI cluster required" >&2; exit 2; }
k=(kubectl --context "$context")
api_ns=cf-controller-api
lab_ns=cf-controller-labs
"${k[@]}" create namespace "$api_ns"
"${k[@]}" create namespace "$lab_ns"
"${k[@]}" label namespace "$lab_ns" pod-security.kubernetes.io/enforce=restricted
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
"${k[@]}" -n "$api_ns" create secret generic cyberforge-token --from-file=token=<(printf '%s' "$CYBERFORGE_TOKEN")
"${k[@]}" -n "$api_ns" create secret generic cf-db --from-literal=url=postgresql://training:disposable-ci-only@postgres:5432/training
"${k[@]}" -n "$api_ns" apply -f - <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
spec:
  replicas: 1
  selector:
    matchLabels: {app: postgres}
  template:
    metadata:
      labels: {app: postgres}
    spec:
      containers:
      - name: postgres
        image: postgres:16
        env:
        - {name: POSTGRES_DB, value: training}
        - {name: POSTGRES_USER, value: training}
        - {name: POSTGRES_PASSWORD, value: disposable-ci-only}
        readinessProbe:
          exec:
            command: ["pg_isready","-U","training","-d","training"]
          periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: postgres
spec:
  selector: {app: postgres}
  ports:
  - {port: 5432, targetPort: 5432}
YAML
"${k[@]}" -n "$api_ns" rollout status deployment/postgres --timeout=150s
docker build --pull -t cyberforge:ci .
k3d image import cyberforge:ci -c cf-validation
helm upgrade --install cyberforge helm/cyberforge --kube-context "$context" -n "$api_ns" --set image=cyberforge:ci --set labMode=controller --set databaseSecret=cf-db --set "labNamespace=$lab_ns" --wait --timeout 180s
"${k[@]}" -n "$api_ns" port-forward --address 127.0.0.1 svc/cyberforge 18000:8000 >/tmp/cf-controller-pf.log 2>&1 &
pf=$!
trap 'kill "$pf" 2>/dev/null || true' EXIT
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:18000/ready >/dev/null; then break; fi
  sleep 1
done
export CF_VERIFY_CONTEXT="$context" CF_VERIFY_LAB_NAMESPACE="$lab_ns"
python scripts/verify_controller.py
