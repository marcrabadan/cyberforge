# Architecture assessment

**Scope.** Commit `19ef49f` of `marcrabadan/cyberforge`. Source paths are relative to the repository root. Tests below used Python 3.12 and temporary SQLite databases. The Kubernetes findings here come from manifest generation, reconciliation code and tests with a substitute Kubernetes client. PostgreSQL lock behavior is inferred from SQL. This report makes no cluster throughput or availability claim.

**Decision.** Retain the single API and the pure graph algorithms. The main obstacle to enterprise use is the unit of persistence and coordination. Topology, evidence, exercises, snapshots and worker state share one JSON document and one mutation lock. Scaling the API replica count leaves those contending operations serialized for each project. There is also a mathematical limit to what the persisted model can express. The failure engine consumes declared asset dependencies. Adding worker capacity cannot make it predict forwarding behavior. [Store transaction](../../cyberforge/store.py#L159) · [Failure model](../../cyberforge/resilience.py#L9) · [API replicas](../../helm/cyberforge/templates/resources.yaml#L67)

## Runtime and integration boundaries

| Boundary | Implementation and classification | Decision |
|---|---|---|
| Browser → API | **FULLY FUNCTIONAL** for local authenticated HTTP transport. The console sends named verbs and JSON through a shared fetch helper. Uvicorn serves the same static assets and API. SCIM has its own router. Static source counting gives 76 decorated HTTP handlers in the 988-line API module and seven in provisioning. The fixture below exercised a real public API contract through FastAPI's in-process client. [Browser](../../cyberforge/static/app.js#L7) · [Startup](../../cyberforge/api.py#L21) · [Project routes](../../cyberforge/api.py#L311) | Keep one deployable application. Separate route groups by inventory, analysis, training and administration while preserving HTTP contracts. Route count alone does not justify splitting deployments. |
| Inventory → analysis | **PARTIALLY FUNCTIONAL** for enterprise change validation. The editor hashes assets, links, layout and controls and checks the client's revision under the mutation lock. IaC also checks the revision. CSV asset import merges fields, while relationship CSV replaces the complete list without a revision argument. A later successful import can replace intervening relationship edits. Snapshots freeze assets, relationships and controls. They omit software component inventory, advisories and their evidence. [Revision](../../cyberforge/designer.py#L8) · [CSV](../../cyberforge/api.py#L330) · [IaC](../../cyberforge/iac.py#L109) · [Snapshot](../../cyberforge/api.py#L361) | Retain revision checks. Apply consistent stale-edit semantics to all replacing writers and declare exactly which state each simulation version covers. |
| API → database | **FULLY FUNCTIONAL** for atomic local project changes and rollback. **PARTIALLY FUNCTIONAL** for independently scaling project subsystems. SQLite uses an immediate write transaction. PostgreSQL selects the project row for update. Both decode the complete document, call an arbitrary project-mutating function, reserialize it and then commit. SQL tables separately represent schema versions, audit, rate limits and SCIM users. [Store](../../cyberforge/store.py#L152) · [Schema](../../cyberforge/migrations.py#L2) · [Rollback test](../../tests/test_store.py#L7) | Retain transactions and the simple local database. Give high-write histories and run records their own keys and lifecycle. Preserve atomic links to immutable model revisions. |
| API → project → Kubernetes | **PARTIALLY FUNCTIONAL** as a general execution architecture. Controller mode first persists requested state. A separate process reconciles a fixed Job or synthetic per-asset Deployments. Desired scale is derived from the failed asset IDs. Observed readiness is read from Deployment status. The direct Kubernetes mode calls the cluster through the API. Local mode responds immediately. [Reserve and finish](../../cyberforge/api.py#L390) · [Job](../../cyberforge/labs.py#L21) · [Reconciler](../../cyberforge/controller.py#L45) · [Deployment](../../cyberforge/recovery_runtime.py#L33) | Retain the controller boundary for actual cluster work. Consolidate cluster ownership behind it after verifying callers and migrating the direct mode. Preserve the local logical runner. |
| Scheduler → storage → webhook | **PARTIALLY FUNCTIONAL** for durable background processing. A CronJob runs at 15-minute intervals and forbids overlapping Jobs. Regression and retention share a transaction. The webhook outbox leases a delivery, runs external I/O outside the transaction, then settles only the matching lease. Pending-only overflow increments a counter and drops the incoming event. The scheduler attempts at most 20 deliveries per cycle in project ID order. [CronJob](../../helm/cyberforge/templates/scheduler.yaml#L4) · [Cycle](../../cyberforge/scheduler.py#L6) · [Ordering](../../cyberforge/store.py#L120) · [Outbox](../../cyberforge/webhooks.py#L21) | Keep the lease and event ID. Document retry/redelivery semantics and surface overflow. Select due work fairly and test backlog drain. There is no demonstrated requirement for an external message broker. |
| Database transition | **PARTIALLY FUNCTIONAL** for migrating an installation. The SQLite → PostgreSQL tool reads and validates project rows, locks the destination table, skips equivalent rows and rejects conflicts. Independent audit and SCIM tables are outside that copy. The production audit endpoint reads the audit table, while development serves the embedded history. The integration test exercises projects and conflicts. [Migrator](../../cyberforge/migrate.py#L8) · [Audit endpoint](../../cyberforge/api.py#L560) · [Migration test](../../tests/test_migrate.py#L10) | Document the supported migration boundary or implement a reconciled migration. Compare source and destination counts and authorization/audit outcomes before approving a cutover. |

## Storage and concurrency findings

1. **A read or edit can cost as much as the project's history.** A get selects and decodes all project data. The API then removes fields from its response. A write serializes that same history, including up to 25 full topology snapshots. Production enforces a 64 MiB limit on the combined serialized project. SQLite development additionally acquires a write lock for the schema check on each connection. Production PostgreSQL skips that initialization and uses a bounded per-process pool. These code paths justify measuring large projects separately in each mode. They do not establish an observed latency threshold. [Connection lifecycle](../../cyberforge/store.py#L31) · [Storage limit](../../cyberforge/store.py#L159) · [Detail response](../../cyberforge/api.py#L324) · [Snapshots](../../cyberforge/api.py#L361)
2. **Routine design work exhausts non-renewable history slots.** An API call creates a snapshot even when the topology is unchanged. The 26th creation failed on an empty test project. The API exposes creation and listing but no snapshot pruning or archival operation. Simulation history separately stops at 100. Incident retention only removes completed incidents. An operator who needs the next comparison must currently leave the normal same-project workflow. [Limits](../../cyberforge/api.py#L361) · [Retention](../../cyberforge/organization.py#L12)
3. **An idle scheduler writes every project.** The tested no-work cycle updated both project rows. The callback returned an empty list, yet passing `system_audit=True` bypasses the unchanged-data fast path. For a populated project the update sends the entire serialized document. The database test below counts update statements at the row boundary, independent of disk-cache behavior. [Cycle](../../cyberforge/scheduler.py#L8) · [Write guard](../../cyberforge/store.py#L168)
4. **Remote cluster latency extends project lock duration.** The controller traverses every project sequentially, calls the mutating reconciliation callback inside the write transaction, then sleeps three seconds after completing the traversal. Recovery issues per-asset Kubernetes requests with five-second request timeouts. Contending writes to that project must wait for these calls. Three seconds is the post-sweep delay, so it cannot be used as a readiness-freshness guarantee. Controller-side failures are logged and retried. Deterministic names, conflict handling and ownership checks help with repeated calls. They do not give a single atomic transaction across SQL and Kubernetes. [Controller](../../cyberforge/controller.py#L45) · [Lock](../../cyberforge/store.py#L159) · [Kubernetes calls](../../cyberforge/recovery_runtime.py#L33)
5. **The existing load check cannot resolve the scaling question.** Its workers all issue the project-list GET. It measures latency, errors and throughput of that route. It does not concurrently import assets, write a heavily used project, render its report or reconcile a delayed run. PostgreSQL has a four-thread, 12-update correctness test. Those are different properties from latency under mixed load. [Benchmark](../../scripts/load_check.py#L4) · [PostgreSQL test](../../tests/test_postgres.py#L7)

## Dependency and module decisions

| Component | Rationale and disposition |
|---|---|
| FastAPI, Uvicorn, Pydantic, static JavaScript | Keep the single-origin deployment and request schemas. The API module imports over twenty domain helpers and owns transport schemas, authorization, command orchestration and reporting. Separate domain command contracts from route wiring. Repartition by callers and shared types before considering processes. [Imports and lifecycle](../../cyberforge/api.py#L11) · [Shared mutate wrapper](../../cyberforge/api.py#L103) · [Deployment](../../Dockerfile#L21) |
| psycopg/pool, Kubernetes client, HTTPX | psycopg serves the production database. The Kubernetes client has real, lazily imported controller and direct-mode callers. HTTPX appears in verification scripts and supplies the TestClient transport. All ship in the same requirements install and runtime image. Keep the capabilities. Consider dev/test, API and controller dependency sets, preserving authentication and each supported entry point when measuring the benefit. The explicit urllib3 floor also constrains transitive resolution. Absence of a direct application import alone cannot justify deleting that constraint. [Requirements](../../requirements.txt#L1) · [Pool](../../cyberforge/store.py#L31) · [Cluster client](../../cyberforge/labs.py#L16) · [HTTPX](../../scripts/load_check.py#L3) · [Image install](../../Dockerfile#L21) |
| PyJWT/crypto, YAML, Prometheus, OpenTelemetry | Keep for verified JWT processing, offline IaC parsing and platform observability respectively. Telemetry counts HTTP routes and samples request spans. OTLP export is opt-in and its SDK/exporter imports are deferred. Keep this instrumentation distinct from simulated events in run records. [OIDC](../../cyberforge/oidc.py#L8) · [IaC](../../cyberforge/iac.py#L1) · [Telemetry](../../cyberforge/telemetry.py#L6) · [Recovery history](../../cyberforge/recovery_runtime.py#L54) |
| Mentor, AI provider adapters, authoring, domain catalogs | Keep authoring schema validation and human review separate from inference. The provider registry already implements Ollama and hosted providers while mentor/authoring retain older call paths. Consolidate operator configuration and transport after mapping compatibility. Catalogs of authored incidents have content value. Their number supplies no evidence of extra simulation mechanisms. [Providers](../../cyberforge/ai_providers.py#L37) · [Mentor](../../cyberforge/mentor.py#L9) · [Authoring](../../cyberforge/authoring.py#L7) · [Catalog factory](../../cyberforge/extended_catalog.py#L4) |
| Build-time OS backports and separate protocol fixtures | The Docker build owns custom signed packages for three runtime libraries, adding patch and build maintenance to each release. Retire that machinery when vendor packages meet the same scan/verification gates. Preserve the separate protocol exercises as integration fixtures. Their real transactions run outside a project model's simulation execution path. [Build](../../Dockerfile#L2) · [Backports](../../security/build_backports.sh#L31) · [Protocol exercises](../../labs/protocols/exercise.py#L19) · [Simulation entry point](../../cyberforge/api.py#L370) |

## Reproduce the distinguishing checks

Run from the checkout with the installed application dependencies. This first check writes only to a temporary SQLite database. Its trigger observes updates issued by the real store.

```bash
CYBERFORGE_ENV=development CYBERFORGE_DATABASE_URL='' CYBERFORGE_WEBHOOKS_JSON='' python - <<'PY'
import os, sqlite3, tempfile
from concurrent.futures import ThreadPoolExecutor
from cyberforge import scheduler, store

with tempfile.TemporaryDirectory() as d:
    os.environ["CYBERFORGE_DB"] = d + "/audit.db"
    for key in ["p", "q"]:
        store.create(key, key)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i: store.change("p", lambda p: p["evidence"].append(i)), range(12)))
    assert sorted(store.get("p")["evidence"]) == list(range(12))
    with sqlite3.connect(store.path()) as db:
        db.executescript("create table writes(id text); create trigger observe after update on projects begin insert into writes values(new.id); end;")
        print(scheduler.cycle())
        print(db.execute("select id from writes order by id").fetchall())
        print(db.execute("select count(*) from audit_events").fetchone()[0])
PY
```

Observed results were 12 retained values, zero scheduler failures, updated rows `[('p',), ('q',)]`, and zero system audit events.

```bash
CYBERFORGE_ENV=development CYBERFORGE_DATABASE_URL='' python - <<'PY'
import os, secrets, tempfile
from collections import Counter
from fastapi.testclient import TestClient
from cyberforge.api import app

with tempfile.TemporaryDirectory() as d:
    os.environ["CYBERFORGE_DB"] = d + "/api.db"
    token = secrets.token_urlsafe(32)
    os.environ["CYBERFORGE_TOKEN"] = token
    with TestClient(app, headers={"Authorization": "Bearer " + token}) as c:
        pid = c.post("/api/projects", json={"name":"Audit fixture"}).json()["id"]
        replies = [c.post(f"/api/projects/{pid}/snapshots") for _ in range(26)]
        print(Counter(r.status_code for r in replies), replies[-1].json())
PY
```

Observed 25 HTTP 200 responses followed by HTTP 422 with detail `Snapshot limit reached`. Seven focused repository tests also passed across `test_store.py` (1), `test_controller_lifecycle.py` (2), `test_recovery_runtime.py` (2) and `test_webhooks.py` (2). Repeat each with `python -m unittest discover -s tests -p test_store.py -v`, substituting the file name. The controller lifecycle and Kubernetes scaling tests use mocks. [Store assertions](../../tests/test_store.py#L7) · [Lifecycle fixtures](../../tests/test_controller_lifecycle.py#L6) · [Kubernetes mock](../../tests/test_recovery_runtime.py#L14) · [Outbox tests](../../tests/test_webhooks.py#L5)

## Acceptance criteria for architectural change

- **First priority, model lifecycle.** A user can record and compare a 26th revision after applying a documented retention policy. Referenced revisions remain retrievable with their original hashes. A stale replacing import returns a conflict and leaves the newer model intact.
- **First priority, transaction boundaries.** With a deliberately delayed substitute cluster client, another writer can commit to the same project before the cluster call returns. Restarting a worker between external execution and acknowledgment converges to one observed run. A no-work scheduler cycle produces zero project updates.
- **Next priority, proven operating envelope.** Publish project counts, data sizes, worker lag, database lock waits and p95/p99 for representative read/write/reconciliation workloads on the declared deployment profile. Verify migration counts and audit histories for old and new storage layouts. Set and meet deployment-specific latency and recovery targets before making an enterprise-scale claim.
