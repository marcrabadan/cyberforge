#!/usr/bin/env bash
# Creates only new disposable namespaces; requires explicit context and consent.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$#" = 3 && "$1" = --context && "$3" = --confirm-disposable ]] || { echo "Usage: $0 --context CONTEXT --confirm-disposable" >&2; exit 2; }
context="$2"
[[ "$(kubectl config current-context)" = "$context" ]] || { echo "Unexpected current context" >&2; exit 2; }
k=(kubectl --context "$context")
suffix="$(python3 -c 'import secrets; print(secrets.token_hex(5))')"
lab="cf-check-lab-$suffix"; outside="cf-check-peer-$suffix"
made_lab=0; made_outside=0
cleanup() {
  if [[ "$made_lab" = 1 ]]; then "${k[@]}" delete namespace "$lab" --wait=false >/dev/null; fi
  if [[ "$made_outside" = 1 ]]; then "${k[@]}" delete namespace "$outside" --wait=false >/dev/null; fi
}
trap cleanup EXIT
"${k[@]}" create namespace "$lab"; made_lab=1
"${k[@]}" create namespace "$outside"; made_outside=1
for ns in "$lab" "$outside"; do
  "${k[@]}" label namespace "$ns" pod-security.kubernetes.io/enforce=restricted
  "${k[@]}" -n "$ns" create serviceaccount cf-probe
  "${k[@]}" -n "$ns" apply -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: probe
spec:
  serviceAccountName: cf-probe
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: python:3.12-slim
      command: ["python","-m","http.server","8080","--bind","0.0.0.0"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      readinessProbe:
        httpGet:
          path: /
          port: 8080
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
YAML
  "${k[@]}" -n "$ns" wait pod/probe --for=condition=Ready --timeout=150s
  "${k[@]}" -n "$ns" exec probe -- python -c 'import os; assert not os.path.exists("/var/run/secrets/kubernetes.io/serviceaccount/token")'
done
lab_ip=$("${k[@]}" -n "$lab" get pod probe -o jsonpath='{.status.podIP}')
peer_ip=$("${k[@]}" -n "$outside" get pod probe -o jsonpath='{.status.podIP}')
probe() {
  "${k[@]}" -n "$1" exec probe -- python -c 'import socket,sys; s=socket.create_connection((sys.argv[1],8080),2); s.close()' "$2"
}
# Positive controls: traffic must work before policy application.
probe "$lab" "$peer_ip"
probe "$outside" "$lab_ip"
# Apply the actual chart's network policy, not a separately invented policy.
helm template cf-isolation helm/cyberforge --namespace "$outside" --set labMode=controller --set databaseSecret=unused --set "labNamespace=$lab" |
  python3 -c 'import sys,yaml; docs=[d for d in yaml.safe_load_all(sys.stdin) if d and d.get("kind")=="NetworkPolicy"]; assert len(docs)==1; print(yaml.safe_dump(docs[0]))' |
  "${k[@]}" apply -f -
# Wait for policy reconciliation. Test both directions and retain a positive control.
blocked=0
for attempt in $(seq 1 30); do
  if ! probe "$lab" "$peer_ip" >/dev/null 2>&1 && ! probe "$outside" "$lab_ip" >/dev/null 2>&1; then
    probe "$lab" 127.0.0.1
    probe "$outside" 127.0.0.1
    blocked=1; break
  fi
  sleep 2
done
[[ "$blocked" = 1 ]] || { echo "NetworkPolicy is not enforced" >&2; exit 1; }
# Admission must reject a deliberately noncompliant spec, without starting it.
if "${k[@]}" -n "$lab" run cf-restricted-check --image=python:3.12-slim --privileged --dry-run=server -o yaml >/dev/null 2>"/tmp/cf-admission-$suffix"; then
  rm -f "/tmp/cf-admission-$suffix"
  echo "Restricted admission unexpectedly accepted privileged pod" >&2; exit 1
fi
grep -qi 'violates PodSecurity' "/tmp/cf-admission-$suffix" || { cat "/tmp/cf-admission-$suffix"; rm -f "/tmp/cf-admission-$suffix"; exit 1; }
rm -f "/tmp/cf-admission-$suffix"
echo "PASS: actual chart isolation, positive controls, restricted admission and no mounted service tokens"
