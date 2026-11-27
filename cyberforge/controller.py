"""Separate trusted process; reconcile fixed benign Jobs from persisted state."""
import logging
import time
from . import store, labs

def reconcile_run(run):
    state=run["state"]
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

def reconcile_once():
    for project in store.list_projects():
        def action(p):
            for run in p["labs"]:
                if run["state"] not in ("requested","provisioning","stopping"): continue
                try: reconcile_run(run)
                except Exception:
                    logging.exception("Lab reconciliation failed; retrying")
        store.change(project["id"],action)

def main():
    if not store.postgres() or not labs.controller_mode():
        raise SystemExit("Controller requires PostgreSQL and controller mode")
    logging.basicConfig(level=logging.INFO)
    while True:
        try: reconcile_once()
        except Exception: logging.exception("Controller cycle failed")
        time.sleep(3)

if __name__=="__main__": main()
