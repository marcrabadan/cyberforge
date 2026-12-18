# P0 · Exercise state and replay

**Owners** · Simulation engine, API and data teams. This phase covers sections 5 and 14 of the [coverage matrix](README.md).

**Implemented for the saved PostgreSQL flow exercise.** The console uses the existing temporal kernel and project store. Browser-only labs remain independent. Other exercise formats keep their own runtimes and scoring rules.

## Try it in the console

1. Sign in as a project editor and open **Exercises → PostgreSQL flow interruption**. Use the sample even in an empty project, or select an application, a database and a firewall from project inventory. Enter a rationale before scheduling and before each decision.
2. Keep the default one-second delay and ten-second block. Select **Schedule new run** and **Next event**. The rule changes to deny. The application degrades while PostgreSQL and the firewall remain up.
3. Advance through the failed connection, wait, retry, exhausted pool, service error and alert. Close the page, sign back in and select **Open saved run**. Advance through rollback and reconnection. Recovery follows the final queue drain. **Run remaining events** processes the same queue without pausing.
4. Choose checkpoint 1 and **Restore as new branch**. Select **Restore flow early**, then **Run remaining events**. Compare with the original. The early path avoids service errors. **Verify replay** checks the selected run against its own decisions, including intermediate checkpoint digests.
5. Export the project report in Governance. Inspect `flow_runs`, the parent checkpoint, decisions, pending timers, causal log and service intervals. A running, cancelled or incomplete attempt is incomplete in the report. Completion indicates modeled recovery and carries no assessment score.

## Boundaries and storage

- The sample declares a checkout service, firewall and PostgreSQL database. Project mode checks three distinct compatible asset IDs and a direct, mandatory `depends_on` edge. A missing or grouped dependency produces `awaiting_dependency`, unknown application state and an incomplete attempt. Review the dependency in Infrastructure and start a fresh run against the corrected revision.
- Project IDs and dependency declarations are inventory evidence. The PostgreSQL protocol, TCP port 5432, enforcement point and single path are assumptions. The model never probes or changes a device. Time advances only on decisions. The seed determines simulated queue depth. Each log entry has a logical second, target, cause sequence and metrics. The first decision whose `through` covers the event identifies the action and rationale.
- Only the same tenant, project and participant can access a run, including through reports, comparison and replay. Project write access is required for decisions. Operators sharing the legacy development token share one identity. Use separate principals or OIDC subjects to test isolation. Database administrators and backups can access stored content. Keep secrets out of reasons.
- Sessions use the existing project document and transaction. Each write locks the project and saves the latest checkpoint, decision history, request fingerprints and audit entry together. Earlier checkpoints are reconstructed from verified decision prefixes. Restoring always creates a branch so the original evidence remains available. No database schema change is required. Existing projects default to an empty list. There is a limit of 128 flow runs per project, including branches. No automatic pruning occurs.
- The API pins the inventory revision, scenario version, logical engine version, seed, settings and selected dependency. Historical runs are read-only after an inventory edit. Replay uses pinned inputs even after an edit and refuses incompatible versions. Compare requires identical inputs. The digest covers the canonical log and service intervals. It checks reproducibility and provides no digital signature.

## API contract

Use authenticated requests under `/api/projects/{pid}/flows`. Each mutation requires an operator-generated `key`, the project `revision` and a nonblank `reason`. Retry the same body and key after an uncertain response. The server returns the current run without a second change or audit entry. A conflicting key, stale revision or stale decision version returns HTTP 409.

| Method and suffix | Behavior |
|---|---|
| GET collection or `/{rid}` | List personal summaries or open one attempt. Inaccessible runs return 404. |
| POST collection | Schedule a new exercise. Optional inputs are `seed`, `delay` (1–3600 s), `duration` (7–3600 s), `max_events` (1–128, default 64) and `selection` with `app`, `database` and `firewall` asset IDs. |
| POST `/{rid}/decisions` | Send the current run `version` and an `action` of `step`, `restore`, `finish`, `cancel` or `branch`. Only `branch` takes a zero-based `checkpoint`. The `restore` action reopens the blocked path. |
| GET `/{rid}/replay` | Rebuild and compare the recorded state. A replay mismatch returns 409. |
| GET `/{rid}/compare/{other}` | Show shared events, first difference, times, metrics and terminal states. |

## Verification

Run `python -m unittest discover -s tests -p test_inc1_flow_sessions.py -v` from the repository root. Repeat with `CYBERFORGE_DATABASE_URL` set to a disposable PostgreSQL database. The suite covers concurrent retries, cancelled and interrupted operations, inventory conflicts, inaccessible runs, checkpoint corruption, branching and the event limit. The Chromium workflow in `scripts/browser_e2e.py` exercises sign-in, reopening, branch comparison, project switching and report export.

For the process restart check, use a disposable database and a single local API worker. Schedule two sample runs with seed 42, delay 1 and duration 10. Finish the first. Advance the second seven times to the alert, stop the worker abruptly and restart with the same database and identity. Check that the run is incomplete. Retry the last decision with its original key and body. Finish and compare both runs. The logs, service intervals and log digests must match.

## Implemented requirements

1. Bind each persistent session to its tenant, project, participant, inventory revision, scenario version and seed. Define what each participant can see and reject stale revisions before writing.
2. Apply each change consistently across configuration, services, dependencies, metrics and logs. Distinguish unknown values, imported facts and modeled consequences. Record each event’s timestamp, triggering action and supporting evidence.
3. Extend the temporal engine to handle retries, cancellation, scheduled changes and interrupted operations. Ensure repeated requests apply each change only once. Keep the temporary browser session independent.
4. Let participants restore, branch and compare runs during an exercise. Record the reasoning behind each decision and any changes awaiting missing information.

## Acceptance test

Create a scenario with an application, PostgreSQL and a firewall. Block the declared flow for a fixed interval. Confirm that the simulation shows failed connections, waits, pool exhaustion, service errors and an alert in causal order. Restore the flow and verify that the queue drains before the system declares recovery.

Repeat from a checkpoint and after restarting the process. The same seed and decisions must produce the same canonical log. Verify that each change takes effect once and that participants cannot access another participant’s session without authorization. Test the event limit, an incompatible revision and an unknown dependency. Interrupted attempts must remain incomplete.
