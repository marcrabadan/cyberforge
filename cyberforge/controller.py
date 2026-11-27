"""Separate trusted process; reconcile fixed benign Jobs from persisted state."""
import logging
import time
from datetime import datetime, timezone, timedelta
from . import store, labs, recovery_runtime

def reconcile_run(run):
    state=run["state"]
    if state in ("requested","provisioning","ready") and run.get("created"):
        age=datetime.now(timezone.utc)-datetime.fromisoformat(run["created"])
        if age>timedelta(minutes=30):
            if run.get("job") is None: run["job"]="cf-"+run["id"]
            labs.stop(run)
            run["state"]="expired"
            return
    if state in ("completed","failed","expired") and not run.get("cleaned"):
        if run.get("job"): labs.stop(run)
        run["cleaned"]=True
        return
    if state=="requested":
        run.update(labs.start(run["id"]))
    elif state=="provisioning":
        run["state"]=labs.status(run)
    elif state=="stopping":
        # Name is deterministic even if provisioning was interrupted before persistence.
        run.setdefault("job","cf-"+run["id"])
        labs.stop(run)
        run["state"]="stopped"
    elif state=="ready":
        # Ready means evidence job succeeded; retain exercise until answered or stopped.
        pass

def reconcile_recovery(run):
    if run["mode"]!="kubernetes": return
    state=run["state"]
    if state in ("requested","provisioning","ready") and datetime.now(timezone.utc)-datetime.fromisoformat(run["created"])>timedelta(minutes=30):
        run["state"]="expired"
        state="expired"
    if state in ("stopping","completed","failed","expired"):
        if not run.get("cleaned"): recovery_runtime.cleanup(run)
        if state=="stopping": run["state"]="stopped"
    elif state in ("requested","provisioning","ready"):
        recovery_runtime.reconcile(run)

def reconcile_once():
    for project in store.list_projects():
        def action(p):
            for run in p["labs"]:
                if run["state"] not in ("requested","provisioning","stopping","ready","completed","failed","expired"): continue
                try: reconcile_run(run)
                except Exception:
                    logging.exception("Lab reconciliation failed; retrying")
            for run in p.get("recovery",[]):
                try: reconcile_recovery(run)
                except Exception:
                    logging.exception("Recovery reconciliation failed; retrying")
        try: store.change(project["id"],action)
        except Exception: logging.exception("Project reconciliation failed; continuing")

def main():
    if not store.postgres() or not labs.controller_mode():
        raise SystemExit("Controller requires PostgreSQL and controller mode")
    logging.basicConfig(level=logging.INFO)
    store.ready()
    while True:
        try: reconcile_once()
        except Exception: logging.exception("Controller cycle failed")
        time.sleep(3)

if __name__=="__main__": main()
