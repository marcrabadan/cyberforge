#!/usr/bin/env bash
set -euo pipefail
context="${ORB_CONTEXT:-orbstack}"
test "$(kubectl config current-context)" = "$context" || { echo "Refusing unexpected Kubernetes context"; exit 1; }
k=(kubectl --context "$context")
# Stop writers before deleting resources. Retain isolation policies until workloads terminate.
wait_pods() {
  local ns="$1" selector="$2"
  for i in $(seq 1 60); do
    [[ -z $("${k[@]}" -n "$ns" get pods -l "$selector" -o name) ]] && return 0
    sleep 2
  done
  echo "Timed out waiting for $selector in $ns" >&2; return 1
}
if "${k[@]}" -n cyberforge get deployment cyberforge-controller >/dev/null 2>&1; then
  "${k[@]}" -n cyberforge scale deployment cyberforge-controller --replicas=0
  wait_pods cyberforge app=cyberforge-controller
fi
if "${k[@]}" -n cyberforge get deployment cyberforge >/dev/null 2>&1; then
  "${k[@]}" -n cyberforge scale deployment cyberforge --replicas=0
  wait_pods cyberforge app=cyberforge
fi
"${k[@]}" -n cyberforge delete jobs -l cyberforge.io/lab=true --ignore-not-found --wait=true
wait_pods cyberforge cyberforge.io/lab=true
if "${k[@]}" get namespace cyberforge-labs >/dev/null 2>&1; then
  "${k[@]}" -n cyberforge-labs delete jobs,deployments -l cyberforge.io/lab=true --ignore-not-found --wait=true
  wait_pods cyberforge-labs cyberforge.io/lab=true
  "${k[@]}" -n cyberforge-labs delete services,networkpolicies -l cyberforge.io/lab=true --ignore-not-found
fi
if helm status cyberforge --kube-context "$context" -n cyberforge >/dev/null 2>&1; then
  helm uninstall cyberforge --kube-context "$context" -n cyberforge
fi
echo "Persistent volume and secret retained intentionally. Active run records may reconcile if controller is restarted."
