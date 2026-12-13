"""AC-0.5 (audit A12): a historical simulation shows the snapshot's names, criticality, zones and edges after the
model is edited, after a reload, in a fresh browser session, and after another user's edit.

Runs against an isolated development API, like browser_e2e.py. The model edits go through the API with a
revision-checked design PUT, as in the audit's reproduction (PRODUCT_ASSESSMENT, finding 1)."""
import json
import os
import sys
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("CYBERFORGE_URL", "http://127.0.0.1:8000")
TOKEN = os.environ["CYBERFORGE_TOKEN"]

def call(path, method="GET", body=None):
    req = Request(BASE + "/api" + path, method=method, data=None if body is None else json.dumps(body).encode(),
                  headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    with urlopen(req, timeout=15) as r:
        return json.load(r)

def edit(prefix, hostname, criticality, zone, keep_edge):
    design = call(prefix + "/design")
    for a in design["assets"]:
        if a["asset_id"] == "app": a.update(hostname=hostname, criticality=criticality, zone=zone)
    if not keep_edge: design["relationships"] = []
    call(prefix + "/design", "PUT", design)

def main():
    project = call("/projects", "POST", {"name": "Historical overlay"})
    prefix = "/projects/" + project["id"]
    header = "asset_id,type,hostname,zone,criticality\n"
    assets = call(prefix + "/assets/import", "POST", {"text": header + "app,service,HistoricApp,OldZone,5\ndb,database,Data,DataZone,5\n", "commit": True})
    assert assets["committed"], assets
    links = call(prefix + "/relationships/import", "POST", {"text": "source_id,target_id,relation_type\napp,db,depends_on\n", "commit": True, "revision": assets["revision"]})
    assert links["committed"], links
    snapshot = call(prefix + "/snapshots", "POST")["id"]
    # The ordinary edit of the audit: rename, lower criticality, move zone, remove the dependency.
    edit(prefix, "CurrentApp", 1, "NewZone", keep_edge=False)
    simulation = call(prefix + "/simulations", "POST", {"snapshot_id": snapshot, "failed": ["db"]})
    assert simulation["affected"] == ["app", "db"] and simulation["model_status"] == "historical", simulation

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None)
        errors = []

        def session(current="CurrentApp"):
            context = browser.new_context()
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(BASE)
            page.locator("#token").fill(TOKEN); page.locator("#token").press("Enter")
            expect(page.locator("#status")).to_have_text("Done", timeout=15000)
            page.locator("#projects").select_option(project["id"])
            expect(page.locator("#assetsTable")).to_contain_text(current)
            page.locator('[data-tab="impact"]').click()
            return context, page

        def check(page, label):
            page.locator("#pastSimulations").select_option(simulation["id"])
            page.locator("#openSimulation").click()
            expect(page.locator("#status")).to_have_text("Done", timeout=15000)
            result = page.locator("#impactResult")
            expect(result).to_contain_text("Historical result")
            expect(result).to_contain_text("1 dependent asset goes down, including 1 with criticality 4–5")
            row = page.locator("#impactTable tbody tr")
            expect(row).to_have_count(1)
            expect(row.first).to_contain_text("HistoricApp")
            expect(row.first).to_contain_text("5")
            expect(row.first).to_contain_text("OldZone")
            expect(row.first).not_to_contain_text("CurrentApp")
            # The graph draws the snapshot's edge and names, not the current model's.
            expect(page.locator("#graph")).to_contain_text("HistoricApp")
            expect(page.locator("#graph")).not_to_contain_text("CurrentApp")
            edges = page.locator("#graph path.edge, #graph line.edge, #graph .edge")
            assert edges.count() >= 1, label + ": no edge drawn"
            print("ok", label)

        context, page = session()
        check(page, "after edit")
        page.reload()
        # The token is held in memory only, so a reload signs out; sign in again.
        expect(page.locator("#signin")).to_be_visible(timeout=15000)
        page.locator("#token").fill(TOKEN); page.locator("#token").press("Enter")
        expect(page.locator("#status")).to_have_text("Done", timeout=15000)
        page.locator("#projects").select_option(project["id"])
        expect(page.locator("#assetsTable")).to_contain_text("CurrentApp")
        page.locator('[data-tab="impact"]').click()
        check(page, "after reload")
        context.close()
        # Another user's edit, then a fresh session.
        edit(prefix, "LaterApp", 2, "LaterZone", keep_edge=False)
        context, page = session("LaterApp")
        check(page, "fresh session after another edit")
        context.close()
        browser.close()
        if errors:
            print("page errors:", errors); sys.exit(1)

if __name__ == "__main__":
    main()
