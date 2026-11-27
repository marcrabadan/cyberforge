#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
context="${ORB_CONTEXT:-orbstack}"
test "$(kubectl config current-context)" = "$context" || { echo "Refusing unexpected Kubernetes context"; exit 1; }
: "${CYBERFORGE_TOKEN:?Set a strong random CYBERFORGE_TOKEN}"
test "${#CYBERFORGE_TOKEN}" -ge 24 || { echo "Token too short"; exit 1; }
docker build -t cyberforge:dev .
kubectl --context "$context" create namespace cyberforge --dry-run=client -o yaml | kubectl --context "$context" apply -f -
kubectl --context "$context" -n cyberforge create secret generic cyberforge-token --from-file=token=<(printf '%s' "$CYBERFORGE_TOKEN") --dry-run=client -o yaml | kubectl --context "$context" apply -f -
kubectl --context "$context" -n cyberforge apply -f - <<'YAML'
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: cyberforge-data
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
YAML
helm upgrade --install cyberforge helm/cyberforge --kube-context "$context" -n cyberforge --wait --timeout 180s
echo "kubectl --context $context -n cyberforge port-forward svc/cyberforge 8000:8000"
