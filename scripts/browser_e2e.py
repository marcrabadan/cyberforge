"""Real Chromium browser against an isolated development API."""
import os
import json
import sys
from datetime import datetime,timezone
from playwright.sync_api import sync_playwright,expect

BASE=os.environ.get("CYBERFORGE_URL","http://127.0.0.1:8000")
EXAMPLES=__import__("pathlib").Path(__file__).resolve().parent.parent/"examples"

def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None)
        page=browser.new_page()
        errors=[]
        requests=[]
        page.on("request",lambda request: requests.append(request.url.split("?")[0]))
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto(BASE)
        def click(id): page.locator("#"+id).click()
        def fill(id,value): page.locator("#"+id).fill(value)
        def done(): expect(page.locator("#status")).to_have_text("Done",timeout=15000)
        def tab(name): page.locator(f'[data-tab="{name}"]').click()
        def open_tool(id):
            if page.locator("#"+id).get_attribute("open") is None: page.locator(f"#{id} > summary").click()

        # Signed-out view, then workspace.
        expect(page.locator("#app")).to_be_hidden()
        fill("token",os.environ["CYBERFORGE_TOKEN"]);page.locator("#token").press("Enter");done()
        expect(page.locator("#app")).to_be_visible();expect(page.locator("#signin")).to_be_hidden()
        fill("projectName","Browser integration");click("create");done()
        expect(page.locator("#homeChecklist")).to_contain_text("Build your inventory")
        expect(page.locator("#sampleBox")).to_be_visible()

        # Infrastructure inventory: bulk import, then the structured editor.
        tab("inventory");open_tool("importTool")
        page.locator("#assetsFile").set_input_files({"name":"assets.csv","mimeType":"text/csv","buffer":b"asset_id,type,hostname,zone,criticality,os,os_version\ndb,database,Database,Data,5,,\napp,service,App,DMZ,5,DemoOS,1\n"})
        click("previewAssets");done();expect(page.locator("#assetsResult")).to_contain_text("Nothing has been imported yet")
        click("commitAssets");done();expect(page.locator("#assetsResult")).to_contain_text("Imported 2 assets")
        expect(page.locator("#assetsTable")).to_contain_text("Database")
        page.locator("#relationsFile").set_input_files({"name":"relationships.csv","mimeType":"text/csv","buffer":b"source_id,target_id,relation_type\napp,db,depends_on\nghost,db,depends_on\n"})
        click("commitRelations");done();expect(page.locator("#relationsResult")).to_contain_text("Nothing was imported")
        page.locator("#relationsFile").set_input_files({"name":"relationships.csv","mimeType":"text/csv","buffer":b"source_id,target_id,relation_type\napp,db,depends_on\n"})
        click("commitRelations");done()
        click("invAdd");fill("invName","vm-db");page.locator("#invType").select_option("virtual_machine");fill("invZone","Data");fill("invIp","10.0.30.11");click("invSave");done()
        expect(page.locator("#invList")).to_contain_text("vm-db")
        page.locator("#invList .inv-item",has_text="Database").click()
        page.locator("#invRunsOn select").select_option("vm-db");click("invSave");done()
        expect(page.locator("#invList")).to_contain_text("on vm-db")
        expect(page.locator("#inventoryMap .edge.rel-runs_on")).to_have_count(1)
        page.locator("#invView").select_option("placement");expect(page.locator("#invList .inv-tree")).to_contain_text("Database")
        page.locator("#invView").select_option("layer")
        # Saving keeps fields the type's form does not normally show (a service with an OS recorded).
        page.locator("#invList .inv-item",has_text="App").first.click();expect(page.locator("#invOs")).to_have_value("DemoOS")
        page.locator("#invCriticality").select_option("4");click("invSave");done();expect(page.locator("#assetsTable")).to_contain_text("DemoOS")
        # A save is refused when someone else changed the asset after it was opened.
        auth={"Authorization":"Bearer "+os.environ["CYBERFORGE_TOKEN"]};url=BASE+"/api/projects/"+page.evaluate("pid")+"/design"
        design=page.request.get(url,headers=auth).json();next(a for a in design["assets"] if a["asset_id"]=="app")["owner"]="Another team"
        assert page.request.put(url,headers=auth,data=design).ok
        page.locator("#invCriticality").select_option("3");click("invSave");expect(page.locator("#status")).to_contain_text("changed by someone else")
        expect(page.locator("#invOwner")).to_have_value("Another team")
        page.locator("#invCriticality").select_option("3");click("invSave");done()
        page.locator("#iacFormat").select_option("compose");page.locator("#iacFile").set_input_files({"name":"compose.yaml","mimeType":"text/yaml","buffer":b"services:\n  sample:\n    image: example\n"});click("iacPreview");done();expect(page.locator("#iacOutput")).to_contain_text("sample");click("iacCommit");done()

        # The deprecated APIs remain available to legacy clients only (ADR-0013).
        expect(page.locator("[data-retired], #drillRunner, #mentorTool, #triageTool, #controlsPanel")).to_have_count(0)
        assert not any(url.endswith("/api/lab-templates") for url in requests)

        # Impact.
        tab("impact")
        click("snapshot");done()
        page.locator("#failedAsset").select_option("db");click("simulate");done()
        expect(page.locator("#impactResult")).to_contain_text("1 dependent asset")
        expect(page.locator("#graph .node.failed")).to_have_count(1)
        sid=page.locator("#resilienceSnapshot").input_value()
        click("resilienceRun");done();expect(page.locator("#resilienceOutput")).to_contain_text("criticality-weighted assets");expect(page.locator("#resilienceOutput")).not_to_contain_text("Resilience score")
        open_tool("regressionTool")
        fill("regFailures","db");click("regCreate");done();expect(page.locator("#regOutput")).to_contain_text('"passed": true')

        # Exercises.
        tab("exercises")
        expect(page.locator("#libraryList")).to_contain_text("Black Horizon")
        open_tool("studioTool")
        fill("scenarioTopic","Synthetic outage")
        click("scenarioManual");done()
        expect(page.locator("#scenarioField-topic")).to_have_value("Synthetic outage")
        page.locator("#scenarioConsent").check()
        page.locator("#scenarioProvider").dispatch_event("change")
        expect(page.locator("#scenarioConsent")).not_to_be_checked()
        with page.expect_popup() as lab_tab:
            page.get_by_role("link", name="Interactive Labs").click()
        lab=lab_tab.value
        lab.locator('#cases a[href="#account"]').click()
        lab.get_by_role("button", name="tasks ws-025").click()
        lab.get_by_role("button", name="history jsmith").click()
        lab.click('[data-action="bind"]')
        lab.click('[data-action="unlock"]')
        lab.click("#verify")
        expect(lab.locator("#verdict")).to_contain_text("Verified")
        lab.close()
        with page.expect_popup() as drill_tab:
            page.get_by_role("link", name="Survive the chaos").click()
        drill=drill_tab.value
        drill.click("#sample")
        drill.click("#start")
        drill.get_by_role("button", name="Repair volume").click()
        drill.click("#verify")
        expect(drill.locator("#status")).to_have_text("Service verified")
        assert drill.evaluate("window.opener === null && !sessionStorage.length")
        drill.close()
        with page.expect_popup() as demo_tab:
            page.get_by_role("link", name="Operator assessment").click()
        demo=demo_tab.value
        expect(demo.locator("#assessment")).to_contain_text("Network operator")
        demo.click('[data-view="infra"]')
        demo.click("#fail")
        expect(demo.locator("#affected")).to_have_text("0")
        demo.click('[data-asset="edge-fw"]')
        expect(demo.locator("#affected")).to_have_text("3")
        demo.click('[data-asset="edge-fw"]')
        expect(demo.locator("#available")).to_have_text("6")
        demo.click('[data-view="incident"]')
        expect(demo.locator("#task")).to_be_visible()
        demo.close()
        open_tool("sdkTool")
        spec={"apiVersion":"cyberforge/v1","kind":"IncidentLab","name":"browser-lab","version":"1.0.0","snapshot_id":sid,"target":"db","scenario":{"title":"Browser custom exercise","topic":"Defensive response","initial":"Synthetic alert requires review.","events":["The team receives an evidence update.","The service owner requests verification."],"goal":"Preserve evidence and recover safely.","protect":"Validate recovery prerequisites.","pressure":"Simulated exposure increases."}}
        page.locator("#sdkFile").set_input_files({"name":"lab.json","mimeType":"application/json","buffer":json.dumps(spec).encode()})
        click("sdkPreview");done();page.locator("#sdkReview").check();click("sdkPublish");done();expect(page.locator("#sdkOutput")).to_contain_text('"published": true')
        page.locator("#libraryOwn").check();expect(page.locator("#libraryList")).to_contain_text("Browser custom exercise");page.locator("#libraryOwn").uncheck()
        page.locator("#recoveryTemplates").select_option("connected-range");click("recoveryStart");done()
        page.locator("#recoveryStage input[placeholder='Checkpoint label']").fill("Baseline")
        page.locator("#recoveryStage").get_by_role("button",name="Save checkpoint").click()
        expect(page.locator("#recoveryStage select")).to_contain_text("Baseline")
        page.locator("#recoveryStage").get_by_role("button",name="Stop lab").click()
        expect(page.locator("#recoveryStage")).to_contain_text("stopped")
        fill("librarySearch","Black Horizon")
        page.locator("#libraryList li",has_text="Black Horizon").get_by_role("button",name="Start").click();done()
        expect(page.locator("#incidentView")).to_contain_text("Black Horizon")
        page.locator("#incidentView").get_by_role("button",name="Contain affected asset").click()
        expect(page.locator("#incidentView")).to_contain_text("Containment reduces simulated exposure")
        click("socSearch");done();expect(page.locator("#socEvents")).to_contain_text("simulation")
        record={"timestamp":datetime.now(timezone.utc).isoformat(),"asset":"database","category":"context","message":"Browser imported authorized test event","outcome":"success"}
        page.locator("#socRunner details > summary").click()
        page.locator("#socFile").set_input_files({"name":"evidence.jsonl","mimeType":"application/x-ndjson","buffer":json.dumps(record).encode()})
        page.locator("#socConsent").check();click("socImport");done();expect(page.locator("#socEvents")).to_contain_text("imported-unverified")
        page.locator("#socSource").select_option("imported-unverified");click("socSearch");done()
        expect(page.locator("#socEvents")).to_contain_text("Browser imported authorized test event")
        page.locator("#socEvents input").first.check()
        fill("socConclusion","Verified imported training observation");click("socNote");done()
        expect(page.locator("#socNotes")).to_contain_text("Verified imported training observation")

        # Readiness and governance.
        tab("team");click("learningLoad");done();expect(page.locator("#learningOutput")).to_contain_text("Historical personal exercise results")
        tab("governance");click("adminLoad");done();page.locator("#adminRestricted").check();page.locator("#adminConfirm").check();click("adminSave");done();expect(page.locator("#adminOutput")).to_contain_text('"restricted": true')

        # Sample environment: exposure ranked by impact, blast radius, rehearsal and report.
        fill("projectName","Sample environment");click("create");done()
        expect(page.locator("#impactResult")).to_be_empty();expect(page.locator("#graph .node.dim")).to_have_count(0)
        page.locator("#sampleChoice").select_option("order-platform");expect(page.locator("#sampleDetail")).to_contain_text("28 assets")
        click("sampleLoad");done()
        expect(page.locator("#metrics")).to_contain_text("28")
        expect(page.locator("#homeExposure")).to_contain_text("CVE-2024-3400")
        tab("exposure")
        expect(page.locator("#exposureSummary")).to_contain_text("17 candidates")
        expect(page.locator("#patchTable")).to_contain_text("Known exploited")
        page.locator("#patchTable .queue > li",has_text="esx-02 (esx-02)").first.get_by_role("button",name="Show blast radius").click();done()
        expect(page.locator("#impactResult")).to_contain_text("dependent asset")
        expect(page.locator("#graph .node.failed")).to_have_count(1)
        # Redundancy: one Kubernetes node down is absorbed by the cluster; losing both DNS servers is not.
        page.locator("#failedAsset").select_option("k8s-node-1");page.locator("#failedAsset2").select_option("");click("simulate");done()
        expect(page.locator("#impactResult")).to_contain_text("no other modeled asset goes down")
        expect(page.locator("#impactResult")).to_contain_text("Running on reduced redundancy")
        expect(page.locator("#graph .node.reduced")).to_have_count(1)
        page.locator("#failedAsset").select_option("dns-01");page.locator("#failedAsset2").select_option("dns-02");click("simulate");done()
        expect(page.locator("#impactResult")).to_contain_text("every member of group dns is down")
        click("architectureReview");done();expect(page.locator("#architectureResults")).to_contain_text("redundancy group dns")
        tab("inventory");expect(page.locator("#relationsTable")).to_contain_text("nodes")
        expect(page.locator("#inventorySummary")).to_contain_text("Compute")
        page.locator("#invView").select_option("placement");expect(page.locator("#invList .inv-tree")).to_contain_text("orders-db");page.locator("#invView").select_option("layer")
        # Security attributes, BGP and software inventories drive detection and prevention.
        page.locator("#invList .inv-item",has_text="edge-rtr-01").click()
        expect(page.locator("#invBgpPeers tbody tr")).to_have_count(2)
        expect(page.locator("#invChecks")).to_contain_text("no inbound prefix filter")
        page.locator("#invList .inv-item",has_text="orders-api").first.click()
        expect(page.locator("#invSwSummary")).to_contain_text("4 software components")
        expect(page.locator("#invChecks")).to_contain_text("moving tag")
        page.locator("#invList .inv-item",has_text="storefront").first.click()
        expect(page.locator("#invVulns")).to_contain_text("CVE-2021-23337")
        page.locator("#invSwFile").set_input_files(str(EXAMPLES/"sbom"/"orders-api.spdx.json"));click("invSwPreview");done()
        expect(page.locator("#invSwResult")).to_contain_text("1 entries were skipped")
        page.locator("#invSwFile").set_input_files(str(EXAMPLES/"sbom"/"storefront.cdx.json"));click("invSwPreview");done()
        expect(page.locator("#invSwResult")).to_contain_text("7 components ready")
        expect(page.locator("#invSwResult")).to_contain_text("0 of 7 will be sent to OSV")
        # A file chosen for one asset is cleared when another asset opens.
        page.locator("#invList .inv-item",has_text="orders-api").first.click();assert page.locator("#invSwFile").input_value()==""
        page.locator("#invList .inv-item",has_text="storefront").first.click()
        page.locator("#invSwFile").set_input_files(str(EXAMPLES/"sbom"/"storefront.cdx.json"))
        prompts=[];page.once("dialog",lambda d:(prompts.append(d.message),d.accept()))
        click("invSwCommit");done();expect(page.locator("#invSwSummary")).to_contain_text("7 software components")
        assert prompts and prompts[0].startswith("Replace the 4 software components"),prompts
        expect(page.locator("#invSwResult")).to_contain_text("4 components before")
        page.locator("#invList .inv-item",has_text="ops-laptop-07").click()
        expect(page.locator("#invChecks")).to_contain_text("Disk encryption is off")
        page.locator("#invAttr-disk_encryption").select_option("true");click("invSave");done()
        expect(page.locator("#invChecks")).not_to_contain_text("Disk encryption is off")
        tab("exposure")
        page.locator("#patchTable .queue > li").first.get_by_role("button",name="Rehearse incident").click();done()
        expect(page.locator("#incidentView")).to_contain_text("Enterprise incident")
        tab("exposure");page.locator(".skip").focus();page.keyboard.press("Enter");expect(page.locator("#exposure")).to_be_visible();expect(page.locator("#main")).to_be_focused()
        tab("governance");click("reportBuild");done()
        expect(page.locator("#reportView")).to_contain_text("Readiness report: Sample environment")
        expect(page.locator("#reportView")).to_contain_text("Single points of failure")
        expect(page.locator("#reportView")).to_contain_text("Redundancy declared for 9 dependents (groups: core, dns, nodes, uplink)")
        tab("home");expect(page.locator("#homeActivity")).to_contain_text("Enterprise incident")
        page.go_back();expect(page.locator("#governance")).to_be_visible()
        # Actual downloads, including stopped recovery at full provisional progress.
        def export():
            tab("governance")
            click("reportBuild");done()
            with page.expect_download() as downloaded:
                click("report")
            data=json.loads(downloaded.value.path().read_text())
            assert data["project_id"]==page.locator("#projects").input_value()
            return data

        def reopen(project_id):
            page.reload()
            fill("token",os.environ["CYBERFORGE_TOKEN"]);click("connect");done()
            page.locator("#projects").select_option(project_id)
            expect(page.locator("#projects")).to_have_value(project_id)

        # Select a real project finding and resume the private rehearsal after sign-in.
        sample_id=page.locator("#projects").input_value()
        tab("exposure")
        page.locator("#patchTable").get_by_role("button",name="Rehearse patch").first.click()
        expect(page.locator("#estateTarget")).to_be_visible()
        assert page.locator("#estateTarget").input_value().startswith("sha256:")
        expect(page.locator("#estateStatus")).to_contain_text("candidate updates available")
        click("estateStart")
        expect(page.locator("#operatorStage")).to_contain_text("Project patch rehearsal")
        expect(page.locator("#operatorStage")).to_contain_text("Inventory candidate unchanged")
        option=page.locator("#operatorAnswer option",has_text="Compare the module")
        page.select_option("#operatorAnswer",option.get_attribute("value"))
        fill("operatorReason","Verify the module and declared dependency paths")
        click("operatorSubmit")
        expect(page.locator("#operatorStage")).to_contain_text("Predict the impact")
        reopen(sample_id)
        tab("exercises")
        expect(page.locator("#operatorOpen")).to_be_enabled()
        click("operatorOpen")
        expect(page.locator("#operatorStage")).to_contain_text("Predict the impact")
        page.locator("#operatorStage").get_by_role("button",name="Abandon attempt").click()
        expect(page.locator("#operatorStage")).to_contain_text("Incomplete attempt")
        patch_report=export()["operator_cases"][0]
        assert patch_report["estate"]["source"]=="Project" and "score" not in patch_report
        fill("projectName","Session evidence");click("create");done()
        session_id=page.locator("#projects").input_value()
        data=export()
        assert not data["assets"] and not data["exercise_summary"]["completed"]
        expect(page.locator("#reportView")).to_contain_text("No completed exercises yet")
        tab("exercises")
        page.select_option("#recoveryTemplates","connected-range");click("recoveryStart");done()
        stage=page.locator("#recoveryStage")
        stage.get_by_role("button",name="Restore",exact=True).click()
        expect(stage).to_contain_text("modeled progress 100%")
        stage.get_by_role("button",name="Stop lab").click()
        expect(stage).to_contain_text("stopped")
        click("recoveryStart");done()
        second=page.locator("#recoveryRuns").input_value()
        stage.get_by_role("button",name="Restore",exact=True).click()
        expect(stage).to_contain_text("modeled progress 100%")
        page.select_option("#missionTemplates","black-ledger");click("missionStart");done()
        mission=page.locator("#missionStage")
        mission.locator(".choice").first.click()
        expect(mission).to_contain_text("Stage 2")
        page.select_option("#incidentTemplate","black-horizon");click("incidentStart");done()
        first=page.locator("#incidentRuns").input_value()
        click("socSearch");done()
        fill("socConclusion","Draft for first incident")
        click("incidentStart");done()
        incident=page.locator("#incidentRuns").input_value()
        assert incident!=first
        expect(page.locator("#socIncident")).to_have_value(incident)
        expect(page.locator("#socConclusion")).to_have_value("")
        view=page.locator("#incidentView")
        view.get_by_role("button",name="Contain affected asset").click()
        expect(view).to_contain_text("Containment reduces simulated exposure")
        click("socSearch");done();page.locator("#socEvents input").first.check()
        fill("socConclusion","Incident two only");click("socNote");done()
        tab("home");expect(page.locator("#homeChecklist li").last).not_to_contain_text("Done.")
        data=export()
        assert data["exercise_summary"]["incomplete"]==5
        assert all("score" not in r and "assessment" not in r for r in data["recovery"])
        expect(page.locator("#reportView")).to_contain_text("No completed exercises yet")
        expect(page.locator("#reportView")).not_to_contain_text("100%")
        reopen(session_id)
        expect(page.locator("#homeActivity")).to_contain_text("Black Horizon")
        tab("exercises")
        page.select_option("#incidentRuns",incident);click("incidentResume");done()
        expect(page.locator("#socIncident")).to_have_value(incident)
        click("socSearch");done();expect(page.locator("#socNotes")).to_contain_text("Incident two only")
        for label in ("Preserve evidence and investigate scope","Protect backup access and verify offline copies",
                      "Restore and verify service","Communicate status and business priorities"):
            button=view.get_by_role("button",name=label)
            button.click();expect(button).to_have_count(0)
        expect(view).to_contain_text("Exercise debrief")
        click("missionResume");done();expect(mission).to_contain_text("Stage 2")
        for result in ("Stage 3","Score:"):
            mission.locator(".choice").first.click()
            expect(mission).to_contain_text(result)
        page.select_option("#recoveryRuns",second);click("recoveryRefresh");done()
        stage.get_by_role("button",name="Finish and score").click()
        expect(stage).to_contain_text("Final modeled objectives: 100%")
        data=export()
        assert data["exercise_summary"]["completed"]==3 and data["exercise_summary"]["incomplete"]==2
        a,b=data["incidents"]
        assert a["id"]==first and not a["investigation"]["notes"] and "scores" not in a
        assert b["id"]==incident and b["debrief"]["outcome"]=="Restored" and b["scores"]
        assert b["investigation"]["notes"][0]["conclusion"]=="Incident two only"
        assert data["recovery"][1]["score"]==100 and "score" not in data["recovery"][0]
        assert len(data["missions"][0]["history"])==3
        expect(mission).to_contain_text("Score: "+str(data["missions"][0]["score"])+"%")
        expect(page.locator("#reportView")).to_contain_text("3 completed, 2 incomplete")
        assert page.pdf(format="A4").startswith(b"%PDF")
        reopen(sample_id)
        expect(page.locator("#inventorySummary")).to_contain_text("Compute")
        data=export()
        assert len(data["assets"])==28 and data["relationships"]
        software=[c for c in data["components"] if c["asset_id"]=="storefront"]
        assert len(software)==7 and not any(c["public"] for c in software)
        assert incident not in {r["id"] for r in data["incidents"]}

        # Example environments load into a new project from Home.
        tab("home");expect(page.locator("#sampleChoice option")).to_have_count(10)
        page.locator("#sampleChoice").select_option("three-tier");expect(page.locator("#sampleDetail")).to_contain_text("fail core-sw")
        click("sampleNew");done()
        expect(page.locator("#projects option:checked")).to_have_text("Example 3: Three-tier web shop")
        expect(page.locator("#sampleLoad")).to_be_hidden()
        tab("impact");page.locator("#failedAsset").select_option("web-01");page.locator("#failedAsset2").select_option("");click("simulate");done()
        expect(page.locator("#impactResult")).to_contain_text("Running on reduced redundancy")

        # Persistent temporal exercise. Resume after sign-in and fork before the failure.
        flow_project=page.locator("#projects").input_value()
        tab("exercises")
        def decision(control, reason, version):
            fill("flowReason", reason)
            click(control)
            expect(page.locator("#flowMessage")).to_have_text(f"Saved checkpoint {version}.")
        decision("flowStart","Observe automatic rollback",0)
        decision("flowStep","Confirm the scheduled block",1)
        expect(page.locator("#flowStatus")).to_contain_text("DEGRADED")
        original=page.locator("#flowRuns").input_value()
        reopen(flow_project)
        tab("exercises")
        expect(page.locator("#flowRuns")).to_have_value(original)
        click("flowOpen")
        expect(page.locator("#flowEvidence")).to_contain_text("Confirm the scheduled block")
        decision("flowFinish","Wait for the queue to drain",2)
        expect(page.locator("#flowStatus")).to_contain_text("Modeled recovery complete")
        page.select_option("#flowCheckpoint","1")
        decision("flowBranch","Try a shorter interruption",1)
        decision("flowRestore","Restore after the first deny",2)
        decision("flowFinish","Verify reconnection",3)
        click("flowReplay")
        expect(page.locator("#flowMessage")).to_contain_text("Replay matched")
        click("flowCompare")
        expect(page.locator("#flowMessage")).to_contain_text("First difference after 2 shared events")
        expect(page.locator("#flowDiff")).to_contain_text("Restore early")
        decision("flowStart","Interrupt this attempt",0)
        decision("flowCancel","Hold for review",1)
        data=export()
        assert [x["state"] for x in data["flow_runs"]]==["completed","completed","cancelled"]
        assert data["flow_runs"][1]["parent"]["id"]==original
        assert data["flow_runs"][2]["aggregate"]=="INCOMPLETE"
        expect(page.locator("#reportView")).to_contain_text("2 completed, 1 incomplete")
        reopen(session_id)
        tab("exercises")
        expect(page.locator("#flowOpen")).to_be_disabled()
        expect(page.locator("#flowStage")).to_be_hidden()

        # Server-graded cases remain private and incomplete until submission.
        page.select_option("#operatorMode","exam")
        page.select_option("#operatorCase","dns")
        click("operatorStart")
        stage=page.locator("#operatorStage")
        expect(stage).to_contain_text("The Broken DNS")
        expect(stage.get_by_role("button",name="Ask for a hint")).to_have_count(0)
        answers=["Compare client reproduction","Stale DNS record","Request the owner to implement · Publish",
                 "Two resolvers return", "Report impact"]
        for n,answer in enumerate(answers):
            if n==2:
                reopen(session_id)
                tab("exercises")
                expect(page.locator("#operatorOpen")).to_be_enabled()
                click("operatorOpen")
            option=page.locator("#operatorAnswer option",has_text=answer)
            expect(option).to_have_count(1)
            page.select_option("#operatorAnswer",option.get_attribute("value"))
            fill("operatorReason","Observed client and resolver evidence")
            click("operatorSubmit")
            expect(stage).to_contain_text("T+"+str(2*n+2)+" min")
        expect(stage).to_contain_text("Passed · 100/100")
        page.select_option("#operatorMode","practice")
        click("operatorStart")
        stage.get_by_role("button",name="Ask for a hint").click()
        expect(stage).to_contain_text("Which observation")
        stage.get_by_role("button",name="Abandon attempt").click()
        expect(stage).to_contain_text("Incomplete attempt")
        data=export()
        assert data["operator_cases"][0]["passed"]
        assert "score" not in data["operator_cases"][1]
        expect(page.locator("#reportView")).to_contain_text("Operator case")
        expect(page.locator("#reportView")).to_contain_text("Observed client and resolver evidence")
        expect(page.locator("#reportView")).to_contain_text("operator-v1/support")

        tab("exercises")
        page.select_option("#operatorLevel","Mid")
        page.locator("#estatePractice summary").click()
        page.select_option("#estateTarget","")
        click("estateStart")
        expect(stage).to_contain_text("16 assets")
        for answer in ["Compare the module","Reduced redundancy without","Implement · Test rollback",
                       "Check active 1.1","Report impact"]:
            option=page.locator("#operatorAnswer option",has_text=answer)
            page.select_option("#operatorAnswer",option.get_attribute("value"))
            fill("operatorReason","Pilot isolated. Peer still serves orders.")
            click("operatorSubmit")
            expect(stage).to_contain_text(answer)
        expect(stage).to_contain_text("Passed · 100/100")
        expect(stage).to_contain_text("Reduced redundancy · orders")
        page.select_option("#incidentTemplate","black-horizon")
        page.check("#incidentTeam")
        click("incidentStart");done()
        view.get_by_label("Decision rationale",exact=False).fill("Protect checkout after a failed pilot")
        view.get_by_role("button",name="Contain affected asset").click()
        expect(view).to_contain_text("Protect checkout after a failed pilot")
        data=export()
        expect(page.locator("#reportView")).to_contain_text("Protect checkout after a failed pilot")
        assert data["operator_cases"][-1]["estate"]["running"]=="1.1"
        assert data["incidents"][-1]["assessment_scope"]=="team"

        if errors: raise AssertionError(errors)
        browser.close()

if __name__=="__main__": main()
