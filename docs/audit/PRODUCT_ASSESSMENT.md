# Product assessment

**Decision.** At commit `19ef49f`, CyberForge can answer “Which recorded services depend on this asset, given these outage rules?” and “How did our team handle this authored scenario?” It has a real, bounded dependency simulator and persistent exercise workflows. A change advisory board needs additional evidence to answer “Will this change preserve reachability, latency, throughput and recovery objectives?” The implementation does not supply that evidence. Use the product as a model review and tabletop workbench. Withhold enterprise infrastructure simulation and change-approval claims until specific fidelity tests pass.

The distinction comes from following an action all the way through execution. Selecting a failed asset sends a request with a snapshot ID. FastAPI retrieves the frozen model, computes a transitive set and paths, records the run and returns the results. The browser then colors nodes. Device type, firmware settings and packets never enter that propagation calculation. Selecting an authored recovery action changes exercise state and scores according to rules. Those are two distinct, useful computations with different meanings. [Impact request and rendering](../../cyberforge/static/app.js#L202) · [API calculation](../../cyberforge/api.py#L370) · [Dependency model](../../cyberforge/core.py#L386) · [Recovery evaluation](../../cyberforge/training.py#L38) · [Simulation accuracy](SIMULATION_ACCURACY.md)

## Audit scope and evidence

The audit covers the Python domain modules, storage and API, browser console and static product site, example models and catalogs, lab runtimes, deployment templates, build and release workflows, and test harnesses at `19ef49f97147bdb25f9ed0d3a315a55de94a0725`. Local discovery with `python -m unittest discover -s tests -v` ran 115 tests on Python 3.12. Of those, 112 passed and three PostgreSQL-dependent tests skipped. All three subsequently passed against disposable PostgreSQL 16.16. The focused suite counts in the other reports overlap this total. The Chromium suite and the independent comparison of 3,024 failure cases provide additional evidence. Customer IdP, target CNI and production recovery objectives remain open deployment gates. [Simulation accuracy](SIMULATION_ACCURACY.md) · [Production readiness](PRODUCTION_READINESS.md)

| Audit question | Report |
| --- | --- |
| What works, at what scope, and what is missing? | [Feature inventory](FEATURE_INVENTORY.md) |
| Which design decisions constrain scale and correctness? | [Architecture assessment](ARCHITECTURE_ASSESSMENT.md) · [Technical debt and reproductions](TECHNICAL_DEBT.md) |
| Which security controls can operators rely on? | [Security assessment](SECURITY_ASSESSMENT.md) |
| What should change first, and how should it be accepted? | [Prioritized roadmap](RECOMMENDED_CHANGES.md) |

## Decisions the operator can support

Ratings concern the decision in the first column. The full capability matrix and deployment gates are in [Feature inventory](FEATURE_INVENTORY.md) and [Production readiness](PRODUCTION_READINESS.md).

| Operator decision | Classification | Demonstrated value and boundary | Disposition |
|---|---|---|---|
| Can an analyst import and edit a small service inventory? | FULLY FUNCTIONAL | The browser test imported two assets, rejected a relationship with a missing endpoint, saved placement and retained a field outside the normal editor. A conflicting save reloaded the other user's value. The editor implements that guard against the current design. [Browser test, lines 33–61](../../scripts/browser_e2e.py#L33) · [Save, lines 283–294](../../cyberforge/static/inventory.js#L283) | Retain preview, conflict recovery and contextual field guidance. |
| Can an architect compute declared outage reach on a frozen model? | FULLY FUNCTIONAL | The HTTP calculation uses the saved assets and links. In Chromium, one node failure in a redundant group preserved its dependent and loss of both DNS members exhausted a group. This verifies logical rules on these examples. [API, lines 361–379](../../cyberforge/api.py#L361) · [Browser assertions, lines 125–132](../../scripts/browser_e2e.py#L125) | Retain the graph as an explicit logical analysis mode. |
| Can an architect explain a historical result using the topology on screen? | BROKEN | After an ordinary edit, the explanation combined old failure membership with new names, criticality and edges. Reproduced below. [View, lines 184–209](../../cyberforge/static/app.js#L184) | Replace the mixed-revision view before using screenshots or reports as change evidence. |
| Can a change manager compare a candidate with a baseline? | PARTIALLY FUNCTIONAL | A regression plan records snapshot digests, runs single-asset failures and checks numeric thresholds. The browser created and passed one plan. Configuration correctness, workload performance and rollback execution are outside the calculation. [Regression evaluator](../../cyberforge/regression.py#L9) · [Comparison](../../cyberforge/resilience.py#L48) · [Browser assertions](../../scripts/browser_e2e.py#L67) | Retain as a dependency regression check. Gate any stronger decision on a separately evidenced model. |
| Can a network engineer predict forwarding for an edited enterprise topology? | MISSING | The browser records BGP peers and flags an absent filter. Impact consumes failed IDs and prerequisite relationships. There is no per-project forwarding result or protocol convergence trace on this path. Dedicated service fixtures have a different scope. [BGP UI test](../../scripts/browser_e2e.py#L136) · [Solver inputs](../../cyberforge/core.py#L448) · [Protocol fixture](../../labs/protocols/compose.yaml) | Keep inventory and linting. Specify one verifiable traffic-flow question before adding a network simulation claim. |
| Can a vulnerability manager prioritize a maintenance investigation? | PARTIALLY FUNCTIONAL | The queue joins candidates to affected dependents if the asset goes offline. The browser found 17 candidates in the order-platform example and launched an impact run. The plan considers up to 500 findings and asks for vendor verification. Its reach calculation concerns loss of the asset, a different event from exploitation of the advisory. [Patch plan](../../cyberforge/training.py#L66) · [Queue wording](../../cyberforge/static/console.js#L105) · [Browser assertions](../../scripts/browser_e2e.py#L112) | Retain candidate triage. Expose coverage, truncation and the modeled maintenance event wherever results are ranked. |
| Can an instructor run a defensive exercise and inspect participants' decisions? | FULLY FUNCTIONAL | Start, action, declared consequence, imported evidence and investigation note were exercised in the browser. Mission scoring uses authored choices. An exercise score establishes performance against that rubric. [Browser assertions](../../scripts/browser_e2e.py#L78) · [Scoring](../../cyberforge/training.py#L46) · [Incident metrics](../../cyberforge/incidents.py#L40) | Retain authored training with visible provenance for each observation. |
| Can a continuity lead certify a recovery plan, including restored business transactions and RTO/RPO? | MISSING | Recovery checks mark scenario objectives healthy from modeled failure sets. A checkpoint stores the chosen failures and a label. Neither result measures recovered data age or successful transactions in the modeled enterprise. [Objective calculation](../../cyberforge/training.py#L38) · [Checkpoint representation](../../cyberforge/api.py#L811) | Position this as rehearsal. Record separately measured restore evidence wherever an operational claim is required. |
| Can a reviewer use the printable readiness report? | PARTIALLY FUNCTIONAL | It builds real inventory, exposure and exercise sections and discloses model limitations. A completed quick drill disappears from the exercise section and a failed analysis can be reported as a missing snapshot. Both were reproduced. [Report composition](../../cyberforge/static/console.js#L269) · [Exercise sections](../../cyberforge/static/console.js#L294) | Consolidate report aggregates and states behind a tested reporting contract. |
| Does the public demo exercise the deployed API? | MOCKED | Its database-failure button toggles fixed counts between zero and three; its decision buttons update local variables. The screenshot builder opens the HTML file directly. The signed-in console separately fetches authenticated API data. [Static demo](../../website/demo.html#L10) · [Site builder](../../scripts/build_product_site.py#L15) · [Live client](../../cyberforge/static/app.js#L7) | Retain as an explicitly illustrative tour. Exclude its images and interactions from product verification. |

## Three discrepancies visible in the product

**1. Historical impact contradicts its own table and map.** In an empty project import the two assets below, then import the relationship `app,db,depends_on` with header `source_id,target_id,relation_type`. Save a snapshot. In the current design, change the name of `app` to `CurrentApp`, its criticality to 1, its zone to `NewZone`, and remove its dependency. Keep the saved snapshot. The audit made these edits with a normal GET and revision-checked PUT to the project's `/design` endpoint. In a fresh browser session select the project, open Impact, choose that snapshot, fail `db` and simulate. [Design endpoint](../../cyberforge/api.py#L792) · [Snapshot storage and run](../../cyberforge/api.py#L361)

```csv
asset_id,type,hostname,zone,criticality
app,service,HistoricApp,OldZone,5
db,server,Data,Core,5
```

**Observed in Chromium.** The summary said “1 dependent asset goes down, including 1 with criticality 4–5.” The table listed `CurrentApp | 1 | NewZone | Data → CurrentApp`. The graph contained zero edges and colored CurrentApp as affected. There was no inventory-changed warning. The response used the right historical criticality. The table joined the response IDs to the current project, and the graph drew current relationships. The stale-snapshot set lives in browser memory. A fresh session cannot recover that evidence. The Exposure shortcut also consults this set to decide whether to reuse the latest snapshot. [Impact table and graph](../../cyberforge/static/app.js#L184) · [Graph projection](../../cyberforge/static/graph.js#L23) · [Staleness tracking](../../cyberforge/static/app.js#L3) · [Exposure shortcut](../../cyberforge/static/console.js#L147)

**2. A completed drill disappears from the readiness report.** In another empty project start the generic DMZ outage quick drill and submit the correct choice. The audit used the public project routes `POST /labs` with template `dmz-outage`, then `POST /labs/{id}/answer` with choice 1. The server returned `completed` and score 100. Open Governance and build the readiness report. The Exercises section said “No completed exercises yet.” The API includes the drill in `report.labs`, but the printable section gathers only incidents, missions and recovery runs. A team could incorrectly report zero completed work. [Answer state](../../cyberforge/api.py#L427) · [Report data](../../cyberforge/api.py#L462) · [Printed rows](../../cyberforge/static/console.js#L298)

**3. The report misdiagnoses a saved snapshot.** In the same asset-free project save one snapshot and build the report. The project API returned one snapshot. The Single points of failure section said “No snapshot saved, so no failure analysis is available.” Snapshot creation accepts an empty asset list, the resilience assessor rejects it, and the report converts every rejected resilience request to the same null value. An operator following this instruction can save more snapshots without resolving the problem. [Snapshot creation](../../cyberforge/api.py#L361) · [Resilience input bounds](../../cyberforge/resilience.py#L4) · [Error conversion](../../cyberforge/static/console.js#L271) · [User-visible text](../../cyberforge/static/console.js#L294)

## Usability and operating envelope

The lab and inventory journeys have useful guidance. The home checklist derives progress from stored assets, links, sources and attempted exercises. It measures activity: one qualifying link satisfies the relationship step and one started exercise satisfies the rehearsal step. The checklist cannot establish inventory coverage or successful recovery. The structured editor highlights missing placements, versions and attachments. The browser test verified the skip link and browser history navigation. This evidence does not establish conformance with an accessibility standard or usability for a particular customer population. [Checklist criteria](../../cyberforge/static/console.js#L16) · [Gap checks](../../cyberforge/static/inventory.js#L44) · [Keyboard and history verification](../../scripts/browser_e2e.py#L161)

Scale changes what a user can do with the same project. Asset CSV import accepts up to 10,000 stored assets. Saving through the structured editor rejects designs above 1,000 assets or 5,000 relationships. Snapshot resilience analysis enforces those latter bounds, too. The map shows up to 150 matching assets and invites filtering. An accepted import can therefore leave a team without the normal edit or resilience workflow for that inventory. These are source-level limits, not measured throughput results. A supported inventory envelope should specify which actions remain available at each size. [CSV commit](../../cyberforge/api.py#L329) · [Editor save](../../cyberforge/static/inventory.js#L283) · [Analysis bounds](../../cyberforge/resilience.py#L4) · [Graph cap and message](../../cyberforge/static/graph.js#L23)

## Browser evidence and reproduction

During the audit the entire checked-in `scripts/browser_e2e.py` completed successfully against a fresh loopback development server and temporary SQLite database. Headless Chromium was **156.0.8078.79**. Only the launch executable was selected explicitly through Playwright because its default downloaded browser was absent. The runner asserts no uncaught page errors at the end. Separate browser sessions against another clean database reproduced the three discrepancies above. The browser suite tests local development authentication, sample inventory, outage calculation, training and reporting. It does not validate production OIDC, a user-supplied network design, or user performance on these tasks. [Test entry point](../../scripts/browser_e2e.py#L11) · [Last assertions](../../scripts/browser_e2e.py#L169)

From the repository root, with the application dependencies installed and Playwright available, the local profile can be reproduced as follows. Select a free port, use a throwaway database and run the test from a second shell with the same exported token and URL. Here the subshell handles those steps together.

```bash
(
  set -eu
  tmp=$(mktemp -d)
  export CYBERFORGE_ENV=development CYBERFORGE_LAB_MODE=local
  export CYBERFORGE_DB="$tmp/browser.sqlite3" CYBERFORGE_URL=http://127.0.0.1:18765
  export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
  python -m uvicorn cyberforge.api:app --host 127.0.0.1 --port 18765 >"$tmp/server.log" 2>&1 &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  for i in $(seq 1 30); do curl -fs "$CYBERFORGE_URL/ready" >/dev/null && break; sleep 1; done
  curl -fs "$CYBERFORGE_URL/ready" >/dev/null
  python scripts/browser_e2e.py
)
```

The as-shipped test uses Playwright's installed Chromium. For the audit machine's system Chromium, the equivalent last command was the following invocation with the Python interpreter containing Playwright.

```python
import runpy
from functools import partialmethod
from playwright.sync_api import BrowserType

BrowserType.launch = partialmethod(BrowserType.launch, executable_path="/usr/bin/chromium")
runpy.run_path("scripts/browser_e2e.py", run_name="__main__")
```

## Acceptance criteria for product use

1. **Before relying on historical output**, the two-asset case above must show HistoricApp at C5 in OldZone, the stored edge and the same affected count across API, table and graph after reload and after another user's edit. The current-design shortcut must identify the revision it actually ran.
2. **Before publishing readiness evidence**, add a completed run of each of the four exercise formats to one project and reconcile counts, states and scores in JSON and print. A saved empty or out-of-bounds snapshot must show its ID and the reason analysis is unavailable. A missing snapshot must offer a different recovery action.
3. **Before supporting an enterprise inventory size**, publish one tested envelope for import, edit, analysis and export. Exercise the limits and the next valid inventory size with an operator-visible outcome for each operation. A partial candidate list or topology view must show displayed and total counts.
4. **Before using the results as change approval**, write down the specific decision, required inputs, model fidelity and independent benchmark. For a network path, compare predicted reachability in both directions before and after a known configuration change to results in a controlled reference topology. For recovery objectives, measure recovery time and recovered data position on an exercised workload. Keep any unsupported dimension labeled unknown.

The cross-cutting priorities, dependencies and release decisions are in [Recommended changes](RECOMMENDED_CHANGES.md).
