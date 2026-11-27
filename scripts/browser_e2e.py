"""Real Chromium browser against an isolated development API."""
import os
import json
from datetime import datetime,timezone
from playwright.sync_api import sync_playwright,expect

def main():
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page()
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000")
        def click(id): page.locator("#"+id).click()
        def fill(id,value): page.locator("#"+id).fill(value)
        def done(): expect(page.locator("#status")).to_have_text("Done",timeout=15000)
        fill("token",os.environ["CYBERFORGE_TOKEN"]);click("connect");done()
        fill("projectName","Browser integration");click("create");done()
        page.locator('[data-tab="intelligence"]').click()
        page.locator("#assetsFile").set_input_files({"name":"assets.csv","mimeType":"text/csv","buffer":b"asset_id,type,hostname,zone,criticality\ndb,server,Database,Data,5\napp,service,App,DMZ,5\n"})
        click("commitAssets");done()
        expect(page.locator("#assetsTable")).to_contain_text("Database")
        page.locator('[data-tab="twin"]').click()
        page.locator("#relationsFile").set_input_files({"name":"relationships.csv","mimeType":"text/csv","buffer":b"source_id,target_id,relation_type\napp,db,depends_on\n"})
        click("commitRelations");done()
        click("designLoad");done();expect(page.locator("#designCanvas svg")).to_be_visible()
        click("snapshot");done()
        click("resilienceRun");done();expect(page.locator("#resilienceOutput")).to_contain_text("Resilience score")
        fill("regFailures","db");click("regCreate");done();expect(page.locator("#regOutput")).to_contain_text('"passed": true')
        page.locator("#iacFormat").select_option("compose");page.locator("#iacFile").set_input_files({"name":"compose.yaml","mimeType":"text/yaml","buffer":b"services:\n  sample:\n    image: example\n"});click("iacPreview");done();expect(page.locator("#iacOutput")).to_contain_text("sample");click("iacCommit");done()
        page.locator('[data-tab="labs"]').click()
        page.locator("#incidentTemplate").select_option("black-horizon")
        click("incidentStart");done();expect(page.locator("#incidentView")).to_contain_text("Black Horizon")
        page.locator("#incidentView").get_by_role("button",name="Contain affected asset").click()
        expect(page.locator("#incidentView")).to_contain_text("Containment reduces simulated exposure")
        click("socSearch");done();expect(page.locator("#socEvents")).to_contain_text("simulation")
        record={"timestamp":datetime.now(timezone.utc).isoformat(),"asset":"database","category":"context","message":"Browser imported authorized test event","outcome":"success"}
        page.locator("#socFile").set_input_files({"name":"evidence.jsonl","mimeType":"application/x-ndjson","buffer":json.dumps(record).encode()})
        page.locator("#socConsent").check();click("socImport");done();expect(page.locator("#socEvents")).to_contain_text("imported-unverified")
        page.locator("#socSource").select_option("imported-unverified");click("socSearch");done()
        expect(page.locator("#socEvents")).to_contain_text("Browser imported authorized test event")
        page.locator("#socEvents input").first.check()
        fill("socConclusion","Verified imported training observation");click("socNote");done()
        expect(page.locator("#socNotes")).to_contain_text("Verified imported training observation")
        click("learningLoad");done();expect(page.locator("#learningOutput")).to_contain_text("Historical personal exercise results")
        if errors: raise AssertionError(errors)
        browser.close()

if __name__=="__main__": main()
