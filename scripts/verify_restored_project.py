"""Seed and verify a synthetic project across separate disposable CI databases."""
import hashlib
import json
import os
import secrets
import sys
from fastapi.testclient import TestClient
from cyberforge.api import app
from cyberforge import provisioning


def main():
    if os.getenv("CI") != "true" or not os.getenv("CYBERFORGE_DATABASE_URL"):
        raise SystemExit("Requires the disposable CI database")
    os.environ["CYBERFORGE_TOKEN"] = secrets.token_urlsafe(32)
    token = secrets.token_urlsafe(32)
    scim = {"Authorization":"Bearer "+token}
    os.environ["CYBERFORGE_SCIM_TOKENS_JSON"] = json.dumps({"restore":hashlib.sha256(token.encode()).hexdigest()})
    with TestClient(app, headers={"Authorization":"Bearer "+os.environ["CYBERFORGE_TOKEN"]}) as c:
        if sys.argv[1] == "seed":
            pid = c.post("/api/projects", json={"name":"Restore check"}).raise_for_status().json()["id"]
            base = "/api/projects/" + pid
            c.post(base+"/examples/three-tier").raise_for_status()
            incident = c.post(base+"/incidents", json={"template":"black-horizon"}).raise_for_status().json()
            c.post(base+"/incidents/"+incident["id"]+"/decision",
                   json={"revision":0,"action":"preserve"}).raise_for_status()
            c.post("/scim/v2/Users", headers=scim, json={"schemas":[provisioning.USER],
                   "externalId":pid,"userName":pid,"active":True}).raise_for_status()
            print(pid, incident["id"], c.get(base).raise_for_status().json()["revision"])
        elif sys.argv[1] == "check":
            pid, rid, revision = sys.argv[2:]
            base = "/api/projects/" + pid
            project = c.get(base).raise_for_status().json()
            report = c.get(base+"/report").raise_for_status().json()
            run = c.get(base+"/incidents/"+rid).raise_for_status().json()
            users = c.get("/scim/v2/Users",headers=scim,params={"filter":f'externalId eq "{pid}"'}).raise_for_status().json()
            assert users["totalResults"] == 1 and users["Resources"][0]["active"]
            assert project["revision"] == revision == report["revision"]
            assert project["snapshots"] and project["components"] and project["relationships"]
            assert run["revision"] == 1 and run["state"] == "active"
            assert report["incidents"][0]["id"] == rid and not report["exercise_summary"]["completed"]
            assert report["incidents"][0]["timeline"] == run["timeline"]
            assert c.get(base+"/audit").raise_for_status().json()
            print("PASS: restored model revision, snapshot, incident, decision, SCIM user and audit via API")
        else:
            raise SystemExit("Expected seed or check")


if __name__ == "__main__":
    main()
