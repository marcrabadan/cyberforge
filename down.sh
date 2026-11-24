#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" == "--helm" ]]; then
  dir="$HOME/.cyberforge/platform"
  [[ -f "$dir/owned" ]] || { echo "No managed platform cluster"; exit 0; }
  if [[ "${2:-}" == "--purge" ]]; then
    echo "Deleting dedicated platform cluster and all its data."
    kind delete cluster --name cyberforge-platform
    rm -f "$dir/kubeconfig" "$dir/owned"
  elif [[ $# -eq 1 ]]; then
    helm --kubeconfig "$dir/kubeconfig" --kube-context kind-cyberforge-platform uninstall cyberforge -n cyberforge --ignore-not-found
    echo "Platform release removed; cluster and inventory PVC retained."
  else
    echo "Usage: ./down.sh --helm [--purge]"; exit 2
  fi
elif [[ $# -eq 0 ]]; then
  if [[ -f "$HOME/.cyberforge/orbstack-runtime.json" ]]; then
    CYBERFORGE_RUNTIME=orbstack python3 -m cyberforge.runtime stop --confirm-dedicated-cluster
  fi
  if [[ -f "$HOME/.cyberforge/runtime.json" ]]; then
    python3 -m cyberforge.runtime stop --confirm-dedicated-cluster
  fi
  echo "Lab resources removed. Stop the foreground CyberForge server with Ctrl-C."
else
  echo "Usage: ./down.sh [--helm [--purge]]"; exit 2
fi
