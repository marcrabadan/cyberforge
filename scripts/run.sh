#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
context="${ORB_CONTEXT:-orbstack}"
test "$(kubectl config current-context)" = "$context" || { echo "Refusing unexpected Kubernetes context"; exit 1; }
: "${CYBERFORGE_TOKEN:?Set a strong random CYBERFORGE_TOKEN}"
test "${#CYBERFORGE_TOKEN}" -ge 24 || { echo "Token too short"; exit 1; }
# The image ships no SQLite (REL-01, D-14): the release needs an existing PostgreSQL Secret with key url.
: "${CYBERFORGE_DATABASE_SECRET:?Set CYBERFORGE_DATABASE_SECRET to a Secret in the cyberforge namespace with key url (PostgreSQL connection string)}"
docker build --pull -t cyberforge:dev .
kubectl --context "$context" create namespace cyberforge --dry-run=client -o yaml | kubectl --context "$context" apply -f -
kubectl --context "$context" -n cyberforge create secret generic cyberforge-token --from-file=token=<(printf '%s' "$CYBERFORGE_TOKEN") --dry-run=client -o yaml | kubectl --context "$context" apply -f -
kubectl --context "$context" -n cyberforge get secret "$CYBERFORGE_DATABASE_SECRET" >/dev/null || { echo "Secret $CYBERFORGE_DATABASE_SECRET not found in namespace cyberforge"; exit 1; }
args=(--set "databaseSecret=$CYBERFORGE_DATABASE_SECRET")
if [[ "${CYBERFORGE_LAB_CONTROLLER:-}" == 1 ]]; then
  labns=cyberforge-labs
  kubectl --context "$context" create namespace "$labns" --dry-run=client -o yaml | kubectl --context "$context" apply -f -
  kubectl --context "$context" label namespace "$labns" pod-security.kubernetes.io/enforce=restricted --overwrite
  args+=(--set labMode=controller --set "labNamespace=$labns")
fi
if [[ -n "${CYBERFORGE_PRINCIPALS_SECRET:-}" ]]; then
  args+=(--set "principalsSecret=$CYBERFORGE_PRINCIPALS_SECRET")
fi
helm upgrade --install cyberforge helm/cyberforge --kube-context "$context" -n cyberforge --wait --timeout 180s "${args[@]}"
echo "kubectl --context $context -n cyberforge port-forward svc/cyberforge 8000:8000"
