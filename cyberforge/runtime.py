"""Explicit local kind cluster lifecycle; no existing cluster or user kubeconfig is used."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

CLUSTER="cyberforge-lab"
def run(args):
    subprocess.run(args,check=True,timeout=240)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["start","stop"])
    p.add_argument("--confirm-dedicated-cluster",action="store_true")
    args=p.parse_args()
    if not args.confirm_dedicated_cluster:
        p.error("Pass --confirm-dedicated-cluster to manage the disposable cyberforge-lab kind cluster")
    folder=Path.home()/".cyberforge"
    folder.mkdir(mode=0o700,exist_ok=True)
    config=folder/"lab.kubeconfig"
    if args.action=="stop":
        run(["kind","delete","cluster","--name",CLUSTER])
        config.unlink(missing_ok=True)
        return
    clusters=subprocess.check_output(["kind","get","clusters"],text=True,timeout=30).splitlines()
    if CLUSTER in clusters:
        raise SystemExit("Dedicated cluster already exists; stop it explicitly first.")
    try:
        run(["kind","create","cluster","--name",CLUSTER,"--kubeconfig",str(config),"--wait","120s"])
        config.chmod(0o600)
        manifest=Path(__file__).resolve().parent.parent/"deployment"/"lab.yaml"
        run(["kubectl","--kubeconfig",str(config),"--context","kind-"+CLUSTER,"apply","-f",str(manifest)])
    except (subprocess.SubprocessError,OSError):
        print("Provisioning failed; cleaning up dedicated cluster",file=sys.stderr)
        run(["kind","delete","cluster","--name",CLUSTER])
        config.unlink(missing_ok=True)
        raise
if __name__=="__main__":
    main()
