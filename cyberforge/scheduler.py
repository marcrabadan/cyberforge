"""Run one scheduled evaluation cycle, using the existing transaction lock."""
from datetime import datetime,timezone
from . import store,regression,organization
def main():
    now=datetime.now(timezone.utc)
    for project in store.list_projects():
        def action(p):
            regression.tick(p,now)
            organization.retain(p,now)
        store.change(project["id"],action)
if __name__=="__main__": main()
