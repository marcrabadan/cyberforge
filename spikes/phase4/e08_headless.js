// E08 headless repeat (Playwright, Chromium). Drives the Workbench through the E08 task and records
// each step's outcome, elapsed time and interaction count. Oracle values come from
// tests/reference/phase4/estate/EXPECTED.json (E05/E06), passed in by run_e08.py.
const { chromium } = require("playwright");
const fs = require("fs");
const [base, outPath, shotDir, oraclePath] = process.argv.slice(2);
const oracle = JSON.parse(fs.readFileSync(oraclePath, "utf8"));

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
  const consoleErrors = [];
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); });
  page.on("pageerror", (e) => consoleErrors.push(String(e)));
  page.on("response", (r) => { if (r.status() >= 400) consoleErrors.push(`HTTP ${r.status()} ${r.request().method()} ${r.url()} ${r.request().postData()} after ${steps.length} steps`); });
  const t0 = Date.now();
  let interactions = 0;
  const steps = [];
  const act = async (fn) => { interactions++; await fn(); };
  const served = async (t = 0) => (await page.locator(`#timeline td[data-c="c1"][data-s="served"][data-t="${t}"]`).innerText()).trim();
  const check = (name, got, expected, extra = {}) => steps.push({ step: name, got, expected, pass: got === expected, elapsed_s: (Date.now() - t0) / 1000, interactions, ...extra });
  const simulate = async (name, events = "[]", budget = "") => {
    await act(() => page.fill("#events", events));
    await act(() => page.fill("#budget", budget));
    await act(() => page.fill("#runname", name));
    await act(() => page.click("#simulate"));
    await page.waitForSelector(`#run-name:text-is("${name}")`);
  };
  const editTo = async (fw, s1) => {
    await act(() => page.selectOption("#fw1", fw));
    await act(() => page.selectOption("#s1", s1));
    await act(() => page.click("#apply"));
    await page.waitForTimeout(150);
  };

  await page.goto(base + "/");
  await act(() => page.click("#new"));
  await page.waitForSelector("#import:not([disabled])");
  await act(() => page.click("#import"));
  await page.waitForSelector("#simulate:not([disabled])");
  check("import from blank project", (await page.locator("#import-status").innerText()).trim(), "Reference estate imported.");

  await simulate("baseline");
  check("baseline served c1", await served(), "UP");

  await editTo("fw-rule-removed", "baseline");
  await simulate("fw-rule-removed");
  check("FW rule edit: served c1", await served(), oracle.E06["fw-rule-removed"].served_c1);
  await page.screenshot({ path: `${shotDir}/e08-fw-rule-removed.png` });
  // From the DOWN service to its cause: count interactions from here.
  const before = interactions;
  await act(() => page.click('#timeline td.DOWN[data-s="served"][data-t="0"]'));
  await page.waitForSelector(".cause-list");
  const causeText = await page.locator("#cause").innerText();
  const toCause = interactions - before;
  const causeOk = ["c1->a1 tcp/443: DENY", "c1->a2 tcp/443: DENY", "rule client-to-app removed", "cmdb-synthetic:dev:a1"].every((s) => causeText.includes(s));
  check("DOWN to cause (FW rule)", causeOk, true, { interactions_to_cause: toCause, limit_ac_1_42: 3 });
  await page.screenshot({ path: `${shotDir}/e08-cause.png` });

  await act(() => page.selectOption("#cmpa", { index: 0 }));
  await act(() => page.selectOption("#cmpb", { index: 1 }));
  await act(() => page.click("#compare"));
  await page.waitForSelector("#cmp-table");
  const cmp = await page.locator("#cmp-table").innerText();
  check("compare baseline vs candidate", /served\s+UP\s+DOWN\s+t=0/.test(cmp), true);

  await act(() => page.click("#revert"));
  await page.waitForTimeout(150);
  await simulate("reverted");
  check("revert restores served", await served(), "UP");

  await editTo("baseline", "vlan120-pruned");
  await simulate("trunk-pruned");
  check("trunk edit: served c1 (derived from E05 a1/a2 gateway reach NO)", await served(), "DOWN",
        { oracle_basis: { a1_reaches_gateway: oracle.E05["vlan120-pruned"].a1_reaches_gateway, a2_reaches_gateway: oracle.E05["vlan120-pruned"].a2_reaches_gateway } });
  await act(() => page.click('#timeline td.DOWN[data-s="served"][data-t="0"]'));
  await page.waitForSelector(".cause-list");
  const trunkCause = await page.locator("#cause").innerText();
  check("trunk cause names L2 and the s1 edit", trunkCause.includes("gateway vlan 120: NO") && trunkCause.includes("VLAN 120 pruned"), true);

  await editTo("baseline", "baseline");
  await simulate("reboot-a1", '[[2, "node_down", "a1"], [3, "node_up", "a1"]]');
  const stepped = [];
  for (let t = 0; t < 6; t++) {
    const app = await page.locator(`#timeline td[data-c="c1"][data-s="app"][data-t="${t}"]`).getAttribute("title");
    stepped.push({ t, served: await served(t), events: (await page.locator("#step-events").innerText()).trim(), app_interval: app });
    await act(() => page.click("#next"));
  }
  check("reboot a1: served stays UP at every step (E06 a1_down_only)", stepped.every((s) => s.served === oracle.E06.a1_down_only.served_c1), true, { stepped });
  check("reboot shown while stepping", stepped.some((s) => s.events.includes("node_down a1")) && stepped.some((s) => s.events.includes("node_up a1")), true);

  await editTo("app-id", "baseline");
  await simulate("app-id");
  check("unsupported App-ID: served c1", await served(), oracle.E06["app-id"].served_c1);
  check("unsupported feature visible", await page.locator(".coverage-note").count() > 0, true);

  await simulate("budget", '[[1, "node_down", "d1"], [2, "node_down", "d2"], [3, "node_up", "d1"]]', "1");
  check("budget failure visible", await page.locator("#budget-banner").count(), 1);
  const notEval = await page.locator('#timeline td.NE[data-s="served"]').count();
  check("unevaluated time shown as not evaluated, not UP", notEval > 0, true, { not_evaluated_cells: notEval });

  // Refresh: the unsupported-feature note and the budget failure must survive.
  await page.reload();
  await page.waitForSelector("#runs .runitem");
  await page.waitForSelector(`#run-name:text-is("budget")`);
  check("budget failure visible after refresh", await page.locator("#budget-banner").count(), 1);
  await act(() => page.click('#runs .runitem:has-text("app-id")'));
  await page.waitForSelector(`#run-name:text-is("app-id")`);
  check("unsupported feature visible after refresh", await page.locator(".coverage-note").count() > 0, true);

  // New edit, then reopen the historical FW-rule run: it must show its own revision and answers.
  await editTo("baseline", "baseline");
  await act(() => page.click('#runs .runitem:has-text("fw-rule-removed")'));
  await page.waitForSelector(`#run-name:text-is("fw-rule-removed")`);
  const runHead = await page.locator("#run").innerText();
  check("historical run after new edit keeps its revision", runHead.includes("revision r2") && (await served()) === "DOWN", true);
  await page.screenshot({ path: `${shotDir}/e08-historical.png` });

  const out = { total_elapsed_s: (Date.now() - t0) / 1000, interactions, steps, console_errors: consoleErrors,
                pass: steps.every((s) => s.pass) && consoleErrors.length === 0 };
  fs.writeFileSync(outPath, JSON.stringify(out, null, 1));
  console.log(JSON.stringify({ pass: out.pass, steps: steps.length, failed: steps.filter((s) => !s.pass).map((s) => s.step), interactions, total: out.total_elapsed_s }));
  await browser.close();
})();
