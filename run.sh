#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Default: host console; use OrbStack explicitly when its context exists.
if [[ $# -eq 0 ]] && kubectl config get-contexts -o name 2>/dev/null | grep -Fxq orbstack; then
  for cmd in python3 kubectl helm; do command -v "$cmd" >/dev/null || { echo "Missing $cmd"; exit 1; }; done
  kubectl --context orbstack get --raw=/readyz >/dev/null
  export CYBERFORGE_RUNTIME=orbstack CYBERFORGE_ENABLE_K8S=1
  echo "Using OrbStack Kubernetes (temporary lab namespaces)"
  exec python3 -m cyberforge
fi
if [[ "${1:-}" != "--helm" ]]; then
  [[ $# -eq 0 ]] || { echo "Usage: ./run.sh [--helm]"; exit 2; }
  for cmd in python3 docker kind kubectl helm; do command -v "$cmd" >/dev/null || { echo "Missing $cmd"; exit 1; }; done
  docker info >/dev/null
  export CYBERFORGE_ENABLE_K8S=1
  exec python3 -m cyberforge
fi
for cmd in docker kind kubectl helm; do command -v "$cmd" >/dev/null || { echo "Missing $cmd"; exit 1; }; done
docker info >/dev/null
umask 077
dir="$HOME/.cyberforge/platform"
mkdir -p "$dir"
config="$dir/kubeconfig"
if [[ ! -f "$dir/owned" ]]; then
  if kind get clusters | grep -Fxq cyberforge-platform; then
    echo "Refusing to adopt existing cluster"; exit 1
  fi
  touch "$dir/owned"
  kind create cluster --name cyberforge-platform --kubeconfig "$config" --wait 120s
fi
[[ -f "$config" ]] || { echo "Missing managed kubeconfig; inspect cluster and run down.sh --helm --purge if appropriate"; exit 1; }
docker build -t cyberforge:local .
kind load docker-image cyberforge:local --name cyberforge-platform
helm --kubeconfig "$config" --kube-context kind-cyberforge-platform upgrade --install cyberforge ./charts/cyberforge --namespace cyberforge --create-namespace --wait --timeout 5m
echo "Open http://127.0.0.1:8080 (Ctrl-C stops port forwarding)"
exec kubectl --kubeconfig "$config" --context kind-cyberforge-platform -n cyberforge port-forward --address 127.0.0.1 svc/cyberforge 8080:8080
