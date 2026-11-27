#!/usr/bin/env bash
set -euo pipefail
context="${ORB_CONTEXT:-orbstack}"
test "$(kubectl config current-context)" = "$context" || { echo "Refusing unexpected Kubernetes context"; exit 1; }
k=(kubectl --context "$context")
# Stop writers before deleting resources. Retain isolation policies until workloads terminate.
if "${k[@]}" -n cyberforge get deployment cyberforge-controller >/dev/null 2>&1; then
  "${k[@]}" -n cyberforge scale deployment cyberforge-controller --replicas=0
  "${k[@]}" -n cyberforge wait --for=delete pod -l app=cyberforge-controller --timeout=120s
fi
if "${k[@]}" -n cyberforge get deployment cyberforge >/dev/null 2>&1; then
  "${k[@]}" -n cyberforge scale deployment cyberforge --replicas=0
  "${k[@]}" -n cyberforge wait --for=delete pod -l app=cyberforge --timeout=120s
fi
"${k[@]}" -n cyberforge delete jobs -l cyberforge.io/lab=true --ignore-not-found
if "${k[@]}" get namespace cyberforge-labs >/dev/null 2>&1; then
  "${k[@]}" -n cyberforge-labs delete jobs,deployments -l cyberforge.io/lab=true --ignore-not-found --wait=true
  "${k[@]}" -n cyberforge-labs wait --for=delete pod -l cyberforge.io/lab=true --timeout=120s
  "${k[@]}" -n cyberforge-labs delete services,networkpolicies -l cyberforge.io/lab=true --ignore-not-found
fi
if helm status cyberforge --kube-context "$context" -n cyberforge >/dev/null 2>&1; then
  helm uninstall cyberforge --kube-context "$context" -n cyberforge
fi
echo "Persistent volume and secret retained intentionally. Active run records may reconcile if controller is restarted."
