"""Build the static product site and generate illustrative assets from its demo."""
import json
import os
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"


def check_assessments(page, check_layout, width):
    """Drive the public UI using an independent answer key, including a failed retake."""
    tracks = {
        "network": [
            ("30", 1, [0, 2]), ("25", 2, [1, 3]),
            (0, "2", [1, 2]), (3, "16", [0, 2]),
        ],
        "infrastructure": [
            (2, 0, [1, 3]), ("0", 3, [0, 2]),
            ("30", 1, [2, 3]), (2, "9", [0, 3]),
        ],
        "soc": [
            (0, [1, 2], 3), ("7", [0, 3], 1),
            ("25", 2, [1, 2]), (1, "420", [2, 3]),
        ],
    }
    root = page.locator("#assessment")

    def download(selector):
        with page.expect_download() as info:
            root.locator(selector).click()
        return json.loads(info.value.path().read_text())

    def answer(value):
        if value is None:
            root.locator("#skip-answer").click()
            return
        if isinstance(value, str):
            root.get_by_role("textbox").fill(value)
        else:
            for index in value if isinstance(value, list) else [value]:
                root.locator(".choice input").nth(index).check()
        root.get_by_role("button", name="Lock answer").click()

    def levels():
        root.get_by_role("link", name="All levels").click()
        root.locator(".case-list").wait_for()

    root.wait_for()
    check_layout()
    for track, cases in tracks.items():
        root.locator(f'[data-role="{track}"]').click()
        assert root.locator(".case-list a").count() == 4
        for level, answers in zip(("junior", "mid", "senior", "architect"), cases):
            link = root.locator(f'a[href="#assessment/{track}/{level}"]')
            link.click()
            root.locator("#knowledge-response").wait_for()
            check_layout()
            if track == "network" and level == "junior":
                answer("abc")
                assert root.get_by_role("alert").inner_text()
            answer(answers[0])
            if track == "network" and level == "junior":
                page.reload()
                root.get_by_text("Decision 2 of 3").wait_for()
            answer(answers[1])
            answer(answers[2])
            assert root.locator(".review, #download-case").count() == 0
            if level == "junior":
                levels()
                partial = download("#download-role")
                assert partial["status"] == "Incomplete" and partial["submitted"] == 0
                assert partial["cases"][0]["locked"] == 3
                assert all("review" not in item and "points" not in item for item in partial["cases"])
                link.click()
            root.locator("#submit-case").click()
            assert root.locator(".review article").count() == 3
            assert root.locator("#decision-title").inner_text() == "3 / 3 correct"
            check_layout()
            levels()
            # Exercise each role at every width, with full coverage on desktop.
            if width != 1440:
                break
        if width == 1440:
            report = download("#download-role")
            assert report["status"] == "All cases submitted" and report["submitted"] == 4
            assert all(case["points"] == 3 and not case["criticalGaps"] for case in report["cases"])

    root.locator('[data-role="network"]').click()
    root.locator('a[href="#assessment/network/junior"]').click()
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator("#retake-case").click()
    answer("30")
    answer(None)
    answer([0, 1, 2])
    root.locator("#submit-case").click()
    result = download("#download-case")
    assert result["points"] == 1 and result["attempt"] == 2
    assert result["criticalGaps"] == ["Choose a scoped repair"]
    assert result["review"][1]["response"] == "Skipped"
    assert result["role"] == "Network operator" and result["level"] == "Junior"
    levels()


def check_practice(page, check_layout):
    def choose(*labels):
        for label in labels:
            page.get_by_label(label).check()
        page.get_by_role("button", name="Submit decision").click()
        check_layout()

    def enter(value):
        page.get_by_role("textbox").fill(value)
        choose()

    def download():
        with page.expect_download() as info:
            page.locator("#export").click()
        return json.loads(info.value.path().read_text())

    def completed(name, count):
        assert page.locator("#decision").inner_text() == "Practice complete"
        assert page.locator("#solution li").count() == count
        assert page.locator("#solution").is_visible()
        report = download()
        assert report["scenario"] == name and report["status"] == "Practice complete"
        assert report["completedSteps"] == report["totalSteps"] == count
        return report

    page.locator("#hint").click()
    choose("api-03")
    assert "Held for review" in page.locator("#task").inner_text()
    choose("api-02")
    report = download()
    assert report["completedSteps"] == 1 and report["status"] == "In progress"
    assert report["guidanceUsed"] and report["retries"] == 1
    page.reload()
    page.get_by_label("Archive the snapshot").wait_for()
    choose("Archive the snapshot")
    choose("Drain api-02", "Move requests")
    choose("Send a small share")
    assert completed("Black Horizon", 4)["simulatedMinutes"] == 11

    page.get_by_role("link", name="Next level").click()
    for _ in range(6):
        enter("wrong-revision")
    assert download()["status"] == "Update required"
    page.locator("#escalate").click()
    enter("r42")
    choose("Pause the rollout", "Capture r42")
    choose("Route traffic back")
    choose("Keep monitoring")
    choose("Record recovery evidence")
    report = completed("Broken Update", 5)
    assert not report["guidanceUsed"] and report["retries"] == 6
    assert "wrong-revision" not in json.dumps(report)

    page.get_by_role("link", name="Next level").click()
    choose("Hold B17", "Preserve the journal")
    enter("T82")
    page.locator("#levels a[href='#incident']").click()
    page.locator("#replay").wait_for()
    page.locator("#levels a[href='#broken-settlement']").click()
    page.get_by_label("Whole euros").wait_for()
    enter("250")
    choose("Keep the hold")
    choose("Record the receipt", "Verify four unique IDs")
    choose("Quarantine the stale retry")
    report = completed("Broken Settlement", 6)
    assert report["retries"] == 0 and len(report["decisions"]) == 6
    page.locator("#replay").click()
    assert page.locator("#export").is_disabled()
    assert page.locator("#response").is_visible()
    assert page.locator("#levels a[href='#incident']").inner_text().endswith("Practice complete")


def check_operations(browser, width):
    """Exercise all static models from the homepage without a server or credentials."""
    page = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce", has_touch=width <= 390)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto((OUT / "index.html").as_uri())
    page.get_by_role("link", name="Launch interactive labs").click()
    expect(page.locator("#cases a")).to_have_count(13)
    page.select_option("#role", "Network Operator")
    expect(page.locator("#cases a")).to_have_count(1)
    page.select_option("#difficulty", "Junior")
    expect(page.locator("#cases")).to_contain_text("No lab")
    page.click("#reset-filter")
    page.evaluate("document.fonts.ready")
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.locator("#local-file").set_input_files({
        "name":"demo.log", "mimeType":"text/plain",
        "buffer": b"linux systemd stop\nOracle ORA-00020 <img src=oops>\npassword=fake-value",
    })
    expect(page.locator("#local-count")).to_contain_text("3 matching")
    assert "fake-value" not in page.content() and not page.locator("#local-results img").count()
    page.fill("#local-query","ora-")
    expect(page.locator("#local-count")).to_contain_text("1 matching")
    page.click("#clear-log")
    assert "ORA-00020" not in page.locator("#local-results").text_content()
    if width == 1440:
        local = page.locator("#local-file")
        for raw in [b"", b"bad", b"[]" , b"x"*262145]:
            local.set_input_files({"name":"events.json","mimeType":"application/json","buffer":raw})
            expect(page.locator("#local-count")).to_contain_text("Use valid")
        import struct
        evtx=bytearray(4096+65536)
        struct.pack_into("<8s",evtx,0,b"ElfFile")
        struct.pack_into("<IHHHH",evtx,32,128,1,3,4096,1)
        struct.pack_into("<8s",evtx,4096,b"ElfChnk")
        struct.pack_into("<III",evtx,4096+40,128,512,544)
        struct.pack_into("<IIQQII",evtx,4096+512,0x2a2a,32,4625,116444736000000000,0,32)
        def binary(data):
            local.set_input_files({"name":"audit.evtx","mimeType":"application/octet-stream","buffer":bytes(data)})
        binary(evtx)
        expect(page.locator("#local-results")).to_contain_text("Record 4625")
        expect(page.locator("#local-results")).to_contain_text("1970-01-01")
        page.select_option("#local-syntax","Get-WinEvent")
        page.fill("#local-query","Get-WinEvent -FilterHashtable @{Id=4625}")
        expect(page.locator("#local-count")).to_contain_text("0 matching")
        binary(evtx[:-1])
        expect(page.locator("#local-count")).to_contain_text("Unsupported")
        evtx[4096+512+28]=0
        binary(evtx)
        expect(page.locator("#local-count")).to_contain_text("Unsupported")
        local.set_input_files({"name":"windows.json","mimeType":"application/json","buffer":
            b'{"TimeCreated":"2026-01-01T10:00:00Z","Id":4625,"Message":"Logon failed","ProviderName":"Security"}'})
        expect(page.locator("#local-results")).to_contain_text("Event ID 4625")
        row={"source":"db","timestamp":"2026-01-01T10:00:00+02:00","message":"offline"}
        local.set_input_files({"name":"events.json","mimeType":"application/json","buffer":json.dumps([row,row]).encode()})
        expect(page.locator("#local-count")).to_contain_text("1 duplicates")
        expect(page.locator("#local-results")).to_contain_text("08:00:00")
        for syntax in ("grep","awk","journalctl","SQL","LogQL","Kusto","Kibana","SPL","Anchored text"):
            page.select_option("#local-syntax", syntax)
            page.fill("#local-query",page.locator("#query-example").inner_text().split(" · ")[1])
            expect(page.locator("#local-count")).to_contain_text("2 matching")
            page.fill("#local-query","(a+)+$")
            expect(page.locator("#local-count")).to_contain_text("Unsupported query")
        page.select_option("#local-syntax", "Get-WinEvent")
        page.fill("#local-query","Get-WinEvent -FilterHashtable @{Id=4625}")
        expect(page.locator("#local-count")).to_contain_text("0 matching")
        page.select_option("#local-syntax", "")
        page.fill("#local-line","2")
        page.click("#local-flag")
        expect(page.locator("#local-evidence")).to_contain_text("offline")
        page.fill("#local-hypothesis","private-case")
        page.fill("#local-next","Check the independent ledger")
        page.click("#local-review")
        expect(page.locator("#local-debrief")).to_contain_text("duplicate delivery")
        expect(page.locator("#local-debrief")).to_contain_text("second independent source")
        page.select_option("#local-group","source")
        expect(page.locator("#local-chart meter")).to_have_count(1)
        page.fill("#local-from","2026-01-01T08:01")
        expect(page.locator("#local-count")).to_contain_text("0 matching")
        page.click("#clear-log")
        assert "offline" not in page.locator("#reader").inner_text()
        assert not page.locator("#local-hypothesis").input_value()
        # An interrupted file read must not repopulate the viewer after Clear.
        page.evaluate("""() => {
          const read = File.prototype.arrayBuffer;
          File.prototype.arrayBuffer = function() {
            File.prototype.arrayBuffer = read;
            return new Promise(resolve => { window.completeRead = () => resolve(read.call(this)); });
          };
        }""")
        local.set_input_files({"name":"late.log","mimeType":"text/plain","buffer":b"late-record"})
        page.click("#clear-log")
        page.evaluate("async () => { await window.completeRead(); await new Promise(requestAnimationFrame); }")
        assert "late-record" not in page.content()
        local.set_input_files({"name":"test.log","mimeType":"text/plain",
                               "buffer":b"secret: |\n  masked-value\n  second-line\nuser@example.org\nallowed-row"})
        expect(page.locator("#local-results")).to_contain_text("allowed-row")
        assert all(t not in page.content() for t in ["masked-value","second-line","user@example.org"])
        page.click("#clear-log")
        assert page.evaluate("async () => !(await indexedDB.databases()).length && !(await caches.keys()).length")
    assert not requests

    def layout():
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, page.url)

    layout()
    rotation = ["window"] + [op + "-web-" + host for host in ("a","b") for op in ("snapshot","drain","patch","restart","check","join")]
    layer = ["prepare","install","activate","validate","rotate"]
    paths = {
        "hybrid": ["grant","keys","azure","collect","test"],
        "campus": ["trunk","stp","bundle","neighbor","wifi","route6","nat","mtu","qos","policy"],
        "maintenance": ["contain"]+layer*3+layer[:-1]+["rollback","compat"]+layer*2,
        "linux": ["retain","prune","restart","replay"],
        "oracle": ["listen","capacity","identity","ledger"],
        "edge": ["lease","time","dns","tls","acl"],
        "cluster": ["freeze","image","memory","volume","quorum","audit"],
        "continuity": ["brief","reserve","fence","sync","promote","return","audit"],
        "account": ["bind","unlock"],
        "patch": rotation,
        "network":["vlan","arp","route","return","dns","scope"],
        "friday":["limit","revert","unlock","reconcile","transaction"],
        "crisis":["decision-" + str(i) for i in [0,1,1,0,1,1,0,0,1]],
    }
    for case, actions in paths.items():
        page.locator(f'#cases a[href="#{case}"]').click()
        page.locator("#work").wait_for()
        layout()
        page.click("#verify")
        assert page.locator("#review").is_hidden()
        if case == "account":
            page.fill("#query", "4740")
            assert "4625" not in page.locator("#events").text_content()
            page.fill("#command","not-a-command")
            page.press("#command","Enter")
            expect(page.locator("#output")).to_contain_text("Unsupported")
            page.fill("#command","history jsmith")
            page.press("#command","Enter")
            expect(page.locator("#output")).to_contain_text("v8")
            page.click('[data-action="unlock"]')
            expect(page.locator("#outcome")).to_contain_text("locked again")
            page.click("#give-up")
            expect(page.locator("#verdict")).to_contain_text("Incomplete")
            page.click("#retry")
        for button in page.locator("#reads button").all():
            button.click()
        if case == "network":
            page.fill("#command", "iptables -S")
            page.press("#command", "Enter")
            expect(page.locator("#output")).to_contain_text("HTTPS denied")
        for key in actions:
            control = page.locator(f'[data-action="{key}"]')
            if width <= 390:
                control.tap()
            else:
                control.click()
        page.fill("#notes","Evidence checked")
        page.click("#verify")
        expect(page.locator("#review")).to_be_visible()
        expect(page.locator("#verdict")).to_have_text("Verified · 100/100")
        assert page.locator("#solution li").count() >= 4
        layout()
        if width == 1440:
            with page.expect_download() as downloaded:
                page.click("#download")
            report = json.loads(downloaded.value.path().read_text())
            assert report["status"] == "Verified" and report["notes"] == "Evidence checked"
            assert report["history"][-1]["label"] == "Verify recovery"
            assert "private-case" not in json.dumps(report)
        page.locator('a[href="#catalog"]').click()
        page.locator("#catalog").wait_for()
    if width == 1440:
        # Use the actual operator controls to verify the additional level constraints.
        for level in ("Junior", "Mid", "Senior", "Architect"):
            page.select_option("#variant",level)
            page.locator('#cases a[href="#patch"]').click()
            page.click("#hint")
            expect(page.locator("#advice")).to_contain_text("hypothesis")
            for read in page.locator("#reads button").all():
                read.click()
            rotation_steps = rotation.copy()
            if level in ("Senior","Architect"):
                rotation_steps.insert(1, "adapter")
            for key in rotation_steps:
                page.click(f'[data-action="{key}"]')
            if level in ("Senior","Architect"):
                page.click("#verify")
                expect(page.locator("#outcome")).to_contain_text("independent")
                page.locator("#reads button",has_text="check independently").click()
            if level=="Architect":
                page.click('[data-action="brief-owner"]')
            page.click("#verify")
            expect(page.locator("#review")).to_be_visible()
            expect(page.locator("#comparison")).to_contain_text("Hints requested · 1")
            page.locator('a[href="#catalog"]').click()
        # Check all level combinations against the same recovery paths used by the UI.
        page.evaluate("""paths => {
          for (const [id, actions] of Object.entries(paths)) {
            for (const level of ['Junior','Mid','Senior','Architect']) {
              const lab = variant(id, level);
              const seen = new Set(Object.keys(lab.reads));
              const apply = key => {
                lab.beforeChange?.();
                const control = lab.actions().find(([name]) => name === key);
                if (!control) throw Error(id + ' missing ' + key);
                control[2](seen);
              };
              const high = level === 'Senior' || level === 'Architect';
              if (high && id === 'patch') apply('adapter');
              actions.forEach(apply);
              if (high) {
                if (!lab.verify(seen)) throw Error(id + ' accepted missing telemetry');
                lab.reads['check independently']();
              }
              if (level === 'Architect') {
                if (!lab.verify(seen)) throw Error(id + ' accepted missing handover');
                apply('brief-owner');
              }
              const error = lab.verify(seen);
              if (error) throw Error(id + ' ' + level + ' ' + error);
            }
          }
        }""", paths)
    assert page.evaluate("!localStorage.length && !sessionStorage.length")
    if width == 1440:
        page.locator(".journey summary").click()
        page.check("#remember")
        stored = page.evaluate("JSON.parse(localStorage.getItem('cyberforge.practice.v1'))")
        assert stored and all(set(r) == {"id", "level", "score", "verified"} for r in stored)
        page.reload()
        expect(page.locator("#summary-count")).to_have_text("13/13 verified")
        page.locator(".journey summary").click()
        page.click("#forget")
        expect(page.locator("#summary-count")).to_have_text("0/13 verified")
        assert page.evaluate("!localStorage.length")
        page.goto((OUT / "index.html").as_uri())
        page.locator("#metrics summary").click()
        page.check("#count-actions")
        expect(page.locator("#totals")).to_contain_text('"landing_view": 1')
        page.uncheck("#count-actions")
        assert page.evaluate("!localStorage.length")
    assert not errors, errors
    page.close()


def check_chaos(page, check_layout):
    page.locator("#simulation").get_by_role("link", name="Survive the chaos").click()
    page.locator("#sample").wait_for()
    check_layout()
    requests = []
    def record(request):
        requests.append(request.url)
    page.on("request", record)

    def upload(contents):
        page.locator("#file").set_input_files({
            "name": "local-only.csv", "mimeType": "text/csv", "buffer": contents,
        })

    for content, expected in [
        (b"source_id,target_id\nsvc,<img>", "Row 2"),
        (b"source_id,target_id\na,b\nb,a", "Circular"),
        (b"source_id,target_id,relation_type,group\na,b,runs_on,ha?", "Invalid dependency group"),
        (b"x" * 65537, "64 KiB"),
    ]:
        upload(content)
        expect(page.locator("#error")).to_contain_text(expected)
        assert page.locator("#start").is_disabled()

    if page.viewport_size["width"] == 1440:
        page.locator("#file").set_input_files({
            "name":"bad.yaml","mimeType":"text/yaml","buffer":b"services:\n  api: &ref test\n  api: *ref"})
        expect(page.locator("#error")).to_contain_text("Unsupported")
        for filename,content,expected in [
            ("links.mmd",b"flowchart LR\ncheckout --> db","checkout,db"),
            ("workload.yml",b"services:\n  shop:\n    depends_on:\n      - db\n  db: {}","shop,db"),
            ("k8s.yaml",b"kind: Service\nmetadata:\n  name: api\nspec:\n  selector:\n    app: web\n---\n"
             b"kind: Pod\nmetadata:\n  name: server\n  labels:\n    app: web","default.Service.api,default.Pod.server")
        ]:
            page.locator("#file").set_input_files({"name":filename,"mimeType":"text/plain","buffer":content})
            expect(page.locator("#declarations")).to_have_value("source_id,target_id\n"+expected)
            page.click("#accept-metadata")
            expect(page.locator("#start")).to_be_enabled()
            page.click("#clear")
        page.locator("#file").set_input_files({
            "name":"services.json", "mimeType":"application/json",
            "buffer":b'{"services":{"api":{"depends_on":["db","db2"],"environment":{"SECRET":"private-123"}},"db":{},"db2":{}}}'})
        page.click("#accept-metadata")
        assert "private-123" not in page.content()
        page.locator("#explore summary").first.click()
        for target in ["db","db2"]:
            page.select_option("#edit-from","api")
            page.select_option("#edit-to",target)
            page.select_option("#edit-kind","group")
            page.fill("#edit-group","ha")
            page.click("#edit-apply")
        page.get_by_role("button", name="Inject fault db",exact=True).click()
        expect(page.locator("#assets")).to_contain_text("Reduced redundancy")
        page.get_by_role("button", name="Inject fault db2").click()
        expect(page.locator("#assets")).to_contain_text("Blocked")
        page.click("#restore")
        page.click("#patch-lab summary")
        page.select_option("#pilot","db")
        for action in ("inspect","save-pilot","stage-pilot","check-pilot"):
            page.click("#"+action)
        expect(page.locator("#patch-status")).to_contain_text("Affected")
        page.click("#activate-pilot")
        expect(page.locator("#assets")).to_contain_text("Reduced redundancy")
        page.click("#check-pilot")
        expect(page.locator("#patch-status")).to_contain_text("Fixed runtime")
        page.click("#rollback-pilot")
        expect(page.locator("#patch-status")).to_contain_text("Affected")
        page.click("#edit-undo")
        page.click("#inspect")
        expect(page.locator("#patch-events")).to_contain_text("would be unavailable")
        expect(page.locator("#assets")).not_to_contain_text("[any ha]")
        page.click("#clear")

    upload(b'\xef\xbb\xbfsource_id,target_id,relation_type\r\n"store-42",api,depends_on\r\n'
           b'api,db,runs_on\r\napi,net,connects_to\r\n')
    page.locator("#map").wait_for()
    assert page.locator("#service").input_value() == "store-42"
    assert "1 informational" in page.locator("#summary").inner_text()
    page.get_by_role("button", name="Inject fault db").click()
    assert "1 direct fault · 2 blocked" in page.locator("#preview-status").inner_text()
    page.get_by_role("button", name="Repair db").click()
    assert "0 direct faults · 0 blocked" in page.locator("#preview-status").inner_text()
    page.select_option("#level", "Mid")
    page.get_by_role("button", name="Inject fault api").click()
    page.click("#start-map")
    assert "Blocked" in page.locator("#assets").inner_text()
    page.get_by_role("button", name="Repair store-42").click()
    assert "blocked" in page.locator("#log").inner_text()
    page.get_by_role("button", name="Repair db").click()
    page.get_by_role("button", name="Repair store-42").click()
    assert page.locator("#solution").is_hidden()
    page.click("#verify")
    assert page.locator("#status").inner_text() == "Service verified"
    assert "db" in page.locator("#steps li").first.inner_text()
    check_layout()

    page.click("#retry")
    page.select_option("#level", "Architect")
    page.select_option("#standby", "db")
    page.click("#start")
    page.get_by_role("button", name="Repair store-42").click()
    page.click("#verify")
    assert "2 of 2" in page.locator("#wave").text_content()
    page.get_by_role("button", name="Repair api").click()
    page.click("#verify")
    assert page.locator("#status").inner_text() == "Service verified"
    check_layout()
    assert not requests, requests
    page.remove_listener("request", record)
    assert page.evaluate("!localStorage.length && !sessionStorage.length")
    page.click("#clear")
    assert "store-42" not in page.content()
    assert page.locator("#file").input_value() == ""
    page.click("#sample")
    page.select_option("#level", "Senior")
    page.click("#start")
    for _ in range(11):
        page.click("#verify")
    assert page.locator("#status").inner_text() == "Recovery incomplete"
    assert page.locator("#solution").is_visible()
    page.reload()
    assert page.locator("#start").is_disabled()
    assert "orders-db" not in page.content()
    page.go_back()
    page.locator("#home").wait_for()


def check_journey(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce", has_touch=width <= 390)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def check_layout():
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, page.url)
        assert not errors, errors

    page.goto((OUT / "index.html").as_uri())
    assert "Vargr Labs" in page.title()
    page.evaluate("Promise.all(Array.from(document.images, i => i.decode()))")
    check_layout()
    if width <= 900:
        page.get_by_role("button", name="Menu").click()
        assert page.locator("#links").is_visible()
        page.keyboard.press("Escape")
        assert not page.locator("#links").is_visible()

    page.get_by_role("button", name="Simulate failure").click()
    assert "3 affected" in page.locator("output").inner_text()
    page.get_by_role("button", name="Restore database").click()
    assert "4 available" in page.locator("output").inner_text()

    check_chaos(page, check_layout)
    page.get_by_role("link", name="Test your skills", exact=True).click()
    check_assessments(page, check_layout, width)
    page.locator('[data-view="infra"]').click()
    page.locator("#infra").wait_for()
    check_layout()
    def node(asset):
        return page.locator(f'#infra [data-asset="{asset}"]')

    def check_counts(failed, blocked, available):
        assert [int(page.locator("#" + key).inner_text()) for key in ("failed", "affected", "available")] == [failed, blocked, available]

    # Check the portal independently of the failure control and impact summary.
    portal = page.locator("#infra button").filter(has_text="portal")
    assert portal.count() == 1
    failure_color = portal.evaluate("el => getComputedStyle(el).backgroundColor")
    check_counts(1, 3, 2)
    page.click("#fail")
    check_counts(0, 0, 6)
    assert page.locator("#impactlist span").all_inner_texts() == ["Available"] * 3
    assert "Available" in portal.text_content()
    # The native buttons transition between colors. Wait for the rendered state.
    expect(portal).to_have_css("background-color", "rgb(9, 38, 45)")
    assert portal.evaluate("el => getComputedStyle(el).backgroundColor") != failure_color
    if width <= 390:
        node("orders-db").tap()
    else:
        node("orders-db").click()
    check_counts(1, 3, 2)
    assert page.locator("#impactlist span").all_inner_texts() == ["Blocked"] * 3
    assert "Blocked" in portal.text_content()
    expect(portal).to_have_css("background-color", failure_color)
    node("replica").click()
    check_counts(1, 0, 6)
    assert "Reduced redundancy" in page.locator("#replica-status").inner_text()
    node("replica").click()
    check_counts(2, 3, 2)
    node("edge-fw").press("Space")
    check_counts(3, 3, 1)
    node("orders-db").press("Enter")
    check_counts(2, 3, 2)
    assert "Waiting for edge-fw" in page.locator("#impactlist").inner_text()
    page.uncheck("#redundancy")
    check_counts(1, 3, 2)
    node("edge-fw").click()
    node("analyst-pc").click()
    check_counts(1, 0, 5)
    node("billing").click()
    check_counts(2, 1, 3)
    portal.click()
    check_counts(3, 0, 3)
    portal.click()
    check_counts(2, 1, 3)
    node("orders-api").click()
    check_counts(3, 1, 2)
    page.click("#fail")
    check_counts(0, 0, 6)
    assert page.locator("#paths path").count() == 5
    assert page.locator("#infra").evaluate("el => el.scrollWidth <= el.clientWidth")
    check_layout()
    page.get_by_role("link", name="Try your own CSV").click()
    page.locator("#browse").wait_for()
    page.go_back()
    page.locator("#infra").wait_for()

    for view in ("overview", "intel", "labs", "incident"):
        page.locator(f'[data-view="{view}"]').click()
        page.locator("#" + view).wait_for()
        check_layout()
        if view == "labs":
            page.get_by_role("button", name="SOC", exact=True).click()
            assert page.locator(".lab .category").all_text_contents() == ["SOC"] * 3

    check_practice(page, check_layout)
    page.get_by_role("link", name="Vargr Labs home").click()
    page.locator("#home").wait_for()
    check_layout()
    page.close()


PUBLIC = "https://vargr-labs.pages.dev/"
PAGES = {
    "index": "Practice cybersecurity incidents, patch simulated servers and recover from outages with 13 free browser labs. No account or installation needed.",
    "labs": "Choose a role and difficulty. Investigate logs, patch a simulated service and verify recovery with scored feedback.",
    "chaos": "Explore dependencies and rehearse service recovery with a fictional topology or an anonymized local file.",
    "demo": "Explore the infrastructure simulator, incident exercises and operator assessment with fictional data.",
}


def prepare_public_site():
    """Brand only the published copies. Keep embedded training and existing storage keys intact."""
    for path in OUT.iterdir():
        if path.suffix not in (".html", ".js"):
            continue
        text = path.read_text(encoding="utf-8")
        text = (text.replace("CyberForge", "Vargr Labs").replace("CYBERFORGE", "VARGR LABS")
                .replace("https://marcrabadan.github.io/cyberforge/", PUBLIC)
                .replace('src="mark.svg"', 'src="wolf.png"')
                .replace('href="mark.svg"', 'href="wolf.png"')
                .replace("cyberforge-", "vargr-labs-"))
        if path.stem in PAGES and path.suffix == ".html":
            description = PAGES[path.stem]
            if path.stem == "index":
                start = text.index('<meta name="description"')
                end = text.index(">", start)
                text = text[:start] + f'<meta name="description" content="{description}"' + text[end:]
                text = text.replace("Install Vargr Labs to save", "Install the CyberForge engine to save")
                text = text.replace("Star or watch Vargr Labs", "Star or watch the project")
            else:
                meta = (f'<meta name="description" content="{description}">\n'
                        f'<link rel="canonical" href="{PUBLIC}{path.stem}">\n'
                        f'<meta property="og:image" content="{PUBLIC}media/social-card.png">\n')
                text = text.replace("</head>", meta + "</head>")
        path.write_text(text, encoding="utf-8")
    urls = [PUBLIC + (key if key != "index" else "") for key in PAGES]
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{url}</loc></url>\n" for url in urls) + "</urlset>\n")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {PUBLIC}sitemap.xml\n")
    with (OUT / "site.css").open("a") as css:
        css.write("\n.brand img { object-fit: contain; aspect-ratio: 1; height: auto }\n")


def main():
    shutil.copytree(ROOT / "website", OUT, dirs_exist_ok=True)
    prepare_public_site()
    media = OUT / "media"
    media.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for key, name in [("infra", "01-topology"), ("incident", "02-incident-command"), ("labs", "03-lab-catalog")]:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((OUT / "demo.html").as_uri() + "#" + key)
            page.evaluate("document.fonts.ready")
            assert page.locator("#" + key).is_visible(), key
            assert not errors, errors
            page.screenshot(path=str(media / (name + ".png")))
            page.close()
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.goto((OUT / "social-card.html").as_uri())
        page.evaluate("document.fonts.ready")
        page.screenshot(path=str(media / "social-card.png"))
        page.close()
        (OUT / "social-card.html").unlink()
        for width in (1440, 900, 390, 320):
            check_operations(browser, width)
            check_journey(browser, width)
        browser.close()
    print("Static site and illustrative assets built in", OUT)

if __name__ == "__main__":
    main()
