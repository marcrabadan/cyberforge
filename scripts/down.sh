#!/usr/bin/env bash
set -euo pipefail
context="${ORB_CONTEXT:-orbstack}"
test "$(kubectl config current-context)" = "$context" || { echo "Refusing unexpected Kubernetes context"; exit 1; }
if helm status cyberforge --kube-context "$context" -n cyberforge >/dev/null 2>&1; then
  helm uninstall cyberforge --kube-context "$context" -n cyberforge
fi
kubectl --context "$context" -n cyberforge delete jobs -l cyberforge.io/lab=true --ignore-not-found
if kubectl --context "$context" get namespace cyberforge-labs >/dev/null 2>&1; then
  kubectl --context "$context" -n cyberforge-labs delete jobs,deployments,services,networkpolicies -l cyberforge.io/lab=true --ignore-not-found
fi
echo "Persistent volume and secret retained intentionally."
