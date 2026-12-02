# Technical debt

Audited revision `19ef49f97147bdb25f9ed0d3a315a55de94a0725`. Priorities reflect the likelihood of an incorrect engineering decision and the cost of recovering from it. P0 blocks use of an affected output for change approval. P1 impairs sustained use. P2 concerns maintenance or optional scope. Commands below run from the repository root with its Python dependencies installed.

## Defects seen through public workflows

| ID | Priority and classification | Evidence and consequence | Engineering disposition |
| --- | --- | --- | --- |
| D1 | P0 · **BROKEN** across import and edit | Created a valid service on a server. CSV accepted changing that server to a router while preserving its hosted workload. Reading and saving the identical design then returned HTTP 422. A snapshot of the invalid design still propagated the router outage to the workload. Probe A reproduces all three responses. [Asset upsert](../../cyberforge/api.py#L329), [row merge](../../cyberforge/core.py#L250), [placement rules](../../cyberforge/core.py#L280), [editor validation](../../cyberforge/designer.py#L15) | Validate the prospective topology as a whole before committing a change from any entry point. Identify incompatible edges, preserve the previous model on failure, and support repair of existing projects. |
| D2 | P1 · **PARTIALLY FUNCTIONAL** across scale limits | The CSV endpoint admits 10,000 assets. With 1,001 trivial assets, import and snapshot simulation succeeded, saving the unmodified design and reading the resilience assessment both returned 422. A user can build a project whose editor cannot save any further edits at its existing size. Probe A. [CSV limit](../../cyberforge/api.py#L339), [design limit](../../cyberforge/api.py#L285), [assessment limit](../../cyberforge/resilience.py#L4) | Establish and expose an explicit supported size for each operation before import. Require an analysis selection workflow if larger inventories remain supported. |
| D3 | P1 · **MISSING** snapshot lifecycle | Twenty-five snapshot writes succeeded. Write 26 returned 422. The API also caps stored simulations at 100. The implemented retention job prunes completed incidents. Neither object type has a public archive or deletion route. Regression plans and published SDK labs refer to snapshot IDs. Probe A and route inspection. [Quotas](../../cyberforge/api.py#L361), [retention](../../cyberforge/organization.py#L12), [plan refs](../../cyberforge/regression.py#L9), [SDK refs](../../cyberforge/api.py#L951) | Archive or rotate unreferenced objects. Show usage and protect referenced evidence. Increasing constants postpones exhaustion. |
| D4 | P1 · **BROKEN** global queue ordering | The patch queue takes the first 500 findings *before* sorting by critical dependencies. With 501 equal-score assets, the only asset whose outage also affects another critical asset was absent. The UI offers blast-radius sorting and “Show all” over this subset. Probe B. [Selection and scoring](../../cyberforge/training.py#L66), [UI sort](../../cyberforge/static/console.js#L95), [queue count](../../cyberforge/static/console.js#L129) | Rank the full eligible population before paging. Return total and filter basis. Reuse outage results per unique asset. |
| D5 | P0 for change validation · **PARTIALLY FUNCTIONAL** IaC ingestion | The bundled Ingress routes two paths to different backends. Failing the orders API service marks the entire ingress affected in the binary graph. The input also declares a separate web backend. The model cannot answer which path still serves traffic. A second Compose import with a removed dependency leaves that dependency in the saved graph. Probe C. [Ingress extraction](../../cyberforge/iac.py#L49), [edge conversion and additive merge](../../cyberforge/iac.py#L101), [shipped fixture tests](../../tests/test_iac_examples.py#L13) | Keep additive import for inventory. Give relationship intent, route scope, removals and operator overrides explicit semantics before treating imports as the desired configuration. |
| D6 | P1 · **PARTIALLY FUNCTIONAL** background persistence | A scheduler pass over two idle SQLite projects issued two project updates and zero audit events. A separate local concurrency experiment retained all twelve updates. In controller mode a Kubernetes network call can run inside the project write transaction. No measurement here establishes throughput on a customer PostgreSQL installation. [Experiments and reproduction](ARCHITECTURE_ASSESSMENT.md), [transaction](../../cyberforge/store.py#L159), [scheduler](../../cyberforge/scheduler.py#L6), [controller](../../cyberforge/controller.py#L45) | Skip idle writes. Claim work in a short transaction, perform bounded I/O, then settle by revision or lease. Benchmark before splitting services. |
| D7 | P2 · **UNNECESSARY** periodic recomputation for unchanged inputs when the purpose is drift detection | A regression plan names two fixed snapshot IDs. The scheduler evaluates the same stored versions upon each due interval and extends history and freshness. A live inventory edit alone cannot enter that comparison. The on-demand comparison and digest checks serve a valid historical purpose. [Plan creation and toggle](../../cyberforge/api.py#L903), [actual inputs and history](../../cyberforge/regression.py#L9), [consumer freshness check](../../cyberforge/regression_gate.py#L5) | Keep a historical replay command. For drift detection, require distinct model, policy or engine revisions on a new evaluation and report last input change separately from last execution. |

## Other maintenance decisions

- **Keep the graph implementation in one place.** `dependency_model` and `propagate` serve both outage and resilience analysis. An explicit mandatory/any-of contract, deterministic output and regression fixtures are worth preserving. The rounded surviving criticality score is used by several features. Give it a shared name, unit and semantic version before using it as a decision threshold. [Dependency traversal](../../cyberforge/core.py#L386), [snapshot score](../../cyberforge/resilience.py#L20), [incident score](../../cyberforge/incidents.py#L39)
- **Separate presentation state from model identity.** The console stores stale snapshot IDs in a JavaScript Set, and the server lists snapshot IDs and creation times in the project response. A reload constructs a fresh Set. “Latest” only identifies the newest saved snapshot. It does not establish that the current editor state matches the simulation input. Persist a model digest and check equality when choosing a snapshot for a current-inventory action. [Browser state](../../cyberforge/static/app.js#L3), [snapshot selection](../../cyberforge/static/console.js#L147), [project response](../../cyberforge/api.py#L324)
- **Keep a single deployable API until a workload justifies an independent service.** Extract model mutation rules from route handlers and make them apply to imports and edits. The D1 round-trip failure demonstrates the cost of separate validation paths. The Kubernetes controller has an actual privilege boundary that justifies an independent process. [Mutation path](../../cyberforge/api.py#L103), [controller deployment](../../helm/cyberforge/templates/controller.yaml)
- **Consolidate optional adapters by responsibility.** The development mentor, tenant provider adapter and webhook sender share redirect policy through a training module. Isolate that HTTP policy from application-specific prompts. Preserve tenant selection, local-only defaults, explicit consent and existing response contracts. The graph functions can run independently of inference. [Local mentor](../../cyberforge/mentor.py#L6), [provider selection](../../cyberforge/ai_providers.py#L37), [webhook transport](../../cyberforge/webhooks.py#L46)
- **Keep the Python API and production dependencies distinguishable in release evidence.** The root requirements declare version ranges. Passing dependency resolution today does not establish which artifacts will resolve in a future rebuild. Record deployment digests and an audited resolution per release while permitting separately reviewed updates. [Requirements](../../requirements.txt), [release criteria](../../docs/release-acceptance.md), [production assessment](PRODUCTION_READINESS.md)

## Probe A · import, edit, simulation and lifecycle

Run on a disposable SQLite database with the development profile. The test creates its own authenticated local client. The sorted failure path contains both assets, including the workload whose placement the editor subsequently rejects.

```bash
python - <<'PY'
import os, secrets, tempfile
from fastapi.testclient import TestClient
from cyberforge.api import app

with tempfile.TemporaryDirectory() as d:
    os.environ.update(CYBERFORGE_ENV="development", CYBERFORGE_LAB_MODE="local",
                      CYBERFORGE_DATABASE_URL="", CYBERFORGE_DB=d+"/project.db",
                      CYBERFORGE_TOKEN=secrets.token_urlsafe(32))
    with TestClient(app, headers={"Authorization":"Bearer "+os.environ["CYBERFORGE_TOKEN"]}) as c:
        def project(name):
            r=c.post("/api/projects", json={"name":name})
            r.raise_for_status()
            return "/api/projects/"+r.json()["id"]
        def csv(p, kind, body):
            r=c.post(p+"/"+kind+"/import", json={"text":body,"commit":True})
            r.raise_for_status()
            assert r.json()["committed"], r.json()["errors"]
        header="asset_id,type,hostname,zone,criticality\n"
        p=project("placement")
        csv(p,"assets",header+"app,service,app,lab,3\nhost,server,host,lab,3\n")
        csv(p,"relationships","source_id,target_id,relation_type\napp,host,runs_on\n")
        csv(p,"assets",header+"host,router,host,lab,3\n")
        design=c.get(p+"/design").json()
        saved=c.put(p+"/design",json=design)
        sid=c.post(p+"/snapshots").json()["id"]
        sim=c.post(p+"/simulations",json={"snapshot_id":sid,"failed":["host"]}).json()
        print("placement", saved.status_code, saved.json().get("detail"), sim["affected"])
        for _ in range(24):
            c.post(p+"/snapshots").raise_for_status()
        extra=c.post(p+"/snapshots")
        print("snapshot 26", extra.status_code, extra.json()["detail"])
        p=project("size")
        csv(p,"assets",header+"".join(f"a{i},server,a{i},lab,3\n" for i in range(1001)))
        sid=c.post(p+"/snapshots").json()["id"]
        assessment=c.get(p+"/resilience/"+sid)
        roundtrip=c.put(p+"/design",json=c.get(p+"/design").json())
        simulation=c.post(p+"/simulations", json={"snapshot_id":sid,"failed":["a0"]})
        print("1001 assets",simulation.status_code,roundtrip.status_code,assessment.status_code,assessment.json()["detail"])
PY
```

Observed results, in order, were `422` with the host-type validation message and `['app', 'host']`, then `422 Snapshot limit reached`, then `200 422 422` with the 1–1,000 asset assessment limit.

## Probe B · remediation ordering

```bash
python - <<'PY'
from cyberforge import core, correlation, training
def asset(i):
    return dict(asset_id=i,type="server",hostname=i,zone="lab",criticality=4,
                software="Example",software_version="1")
assets = [asset(f"a{i:03}") for i in range(501)]
dep = core.relation("a000", "a500", "depends_on")
adv = dict(id="fixture",component="software",product="Example",affected_version="1",
           fixed_version="2",severity=6,known_exploited=False,source="fixture")
p = dict(assets=assets,relationships=[dep],advisories=[adv])
queue = training.patch_plan(p)
print(len(correlation.findings(p)), len(queue), "a500" in {r["asset_id"] for r in queue},
      core.impact(assets,[dep],["a500"])["critical_affected"])
PY
```

Observed `501 500 False ['a000', 'a500']`. The two-asset critical impact is unique in this graph. Changing the queue sort in the browser cannot surface the omitted record.

## Probe C · IaC and the graph

```bash
python - <<'PY'
from pathlib import Path
from cyberforge import core, designer, iac
s = iac.parse("kubernetes", Path("examples/iac/kubernetes.yaml").read_text())
names = {a["asset_id"]: a["hostname"] for a in s["assets"]}
target = next(i for i, name in names.items() if name == "service/orders-api")
print("affected", sorted(names[i] for i in core.impact(s["assets"],s["relationships"],[target])["affected"]))
p = dict(assets=[], relationships=[])
for dep_line in ("    depends_on: [db]\n", ""):
    config = "services:\n  web:\n    image: web\n"+dep_line+"  db:\n    image: db\n"
    preview = iac.parse("compose", config)
    iac.apply(p, preview, designer.revision(p))
    print("edges in import, saved edges", len(preview["relationships"]), len(p["relationships"]))
PY
```

Observed affected names were `ingress/storefront` and `service/orders-api`. Edge counts were `1 1` then `0 1`. The first observation is a calculation on imported metadata. It supplies no live Kubernetes routing evidence. The second follows the additive import contract and matters when using that workflow to review deletions.
