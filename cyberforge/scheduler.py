"""Run one scheduled cycle; isolate failures and audit successful changes atomically."""
import logging
from datetime import datetime,timezone
from . import store,regression,organization,webhooks

def cycle(now=None):
    now=now or datetime.now(timezone.utc); failures=0; deliveries=0
    for project in store.list_projects():
        def action(p):
            ran=regression.tick(p,now)
            removed=organization.retain(p,now)
            return (["scheduler regression plans executed: "+str(ran)] if ran else [])+(["scheduler incident retention removed: "+str(removed)] if removed else [])
        try: store.change(project["id"],action,system_audit=True)
        except Exception:
            failures+=1
            logging.exception("Scheduled project evaluation failed")
        if deliveries<20 and webhooks.configuration():
            try:
                if webhooks.deliver_project(project["id"],now): deliveries+=1
            except Exception:
                failures+=1;logging.exception("Webhook delivery cycle failed")
    failures+=outbox_cycle(now)
    return failures

def outbox_cycle(now=None):
    """AC-1.26: deliver the versioned model's webhook events (twin.outbox) when PostgreSQL and an endpoint exist."""
    import os
    if not os.getenv("CYBERFORGE_DATABASE_URL") or not webhooks.configuration(): return 0
    from .twin import outbox,store as twin_store
    _,twin_app,_=twin_store.default_dsns()
    twin=twin_store.Twin(twin_app)
    try:
        _,failed=outbox.deliver_due(twin,now=now)
    except Exception:
        logging.exception("Webhook outbox cycle failed");return 1
    finally: twin.close()
    return failed

def main():
    logging.basicConfig(level=logging.INFO)
    store.ready()
    if cycle(): raise SystemExit(1)
if __name__=="__main__": main()
