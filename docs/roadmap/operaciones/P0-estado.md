# P0 · Exercise state and replay

**Proposed owners** · Simulation engine, API and data teams. This phase covers sections 5 and 14 of the [coverage matrix](README.md).

CyberForge already supports inventory revisions, controlled changes and a temporal engine with seeded events, causal tracking, checkpoints and replay. Web labs keep their own state in memory. Running a web lab leaves project history unchanged.

## Remaining work

1. Bind each persistent session to its tenant, project, participant, inventory revision, scenario version and seed. Define what each participant can see and reject stale revisions before writing.
2. Apply each change consistently across configuration, services, dependencies, metrics and logs. Distinguish unknown values, imported facts and modeled consequences. Record each event’s timestamp, triggering action and supporting evidence.
3. Extend the temporal engine to handle retries, cancellation, scheduled changes and interrupted operations. Ensure repeated requests apply each change only once. Keep the temporary browser session independent.
4. Let participants restore, branch and compare runs during an exercise. Record the reasoning behind each decision and any changes awaiting missing information.

## Acceptance test

Create a scenario with an application, PostgreSQL and a firewall. Block the declared flow for a fixed interval. Confirm that the simulation shows failed connections, waits, pool exhaustion, service errors and an alert in causal order. Restore the flow and verify that the queue drains before the system declares recovery.

Repeat from a checkpoint and after restarting the process. The same seed and decisions must produce the same canonical log. Verify that each change takes effect once and that participants cannot access another participant’s session without authorization. Test the event limit, an incompatible revision and an unknown dependency. Interrupted attempts must remain incomplete.
