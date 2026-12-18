# P4 · Distributed services, continuity and chaos

**Proposed owners** · SRE, platform, database administration and architecture teams. This phase requires [P0](P0-estado.md), [P1](P1-operaciones.md) and the metrics from [P2](P2-formacion.md). It covers sections 11–14.

The website simulates degraded service across a distributed system and a crisis with nine milestones. Each decision advances the clock. Costs are fictional and the rules cover a limited set of outcomes. CyberForge’s existing Kubernetes deployment and synthetic Jobs support product operations. Exercises for administering an arbitrary cluster remain open.

## Repeatable local drill

Open `labs.html#continuity`. Read all four diagnostics before acting. Rehearse both plans from the same fixed starting state.

1. Brief leadership, repair locally, recover the missing receipts and reconcile. The expected outage is six minutes.
2. Restart. Brief leadership, reserve capacity, fence A, recover the journal, promote B, fail back and audit. The expected outage is seven minutes. Promotion before fencing or without capacity or replication evidence must fail.
3. Compare the JSON reports. Both plans end with A as sole writer and four reconciled receipts. Costs assume €1,000 per unavailable minute. Loss stays unknown until reconciliation. The model assumes buffered writes during failback. It does not measure a real database.

Open `labs.html#hybrid` for a zone outage. Route 45 requests/s to either standby after restoring scoped identity and regional key access. Check trace H17, restore collection and verify externally. The model samples 100 synthetic requests per second with a 3,000 ms timeout. It uses nearest-rank percentiles. Each action accounts for one minute at the prior traffic split. Only a standby receiving traffic accrues modeled capacity units. The 12,000 rejection budget and 500 ms p95 target belong to this fictional service. They provide no CyberForge capacity evidence.

Use `labs.html#cluster` to reproduce image, memory, volume and quorum faults. A probe change alone cannot validate integrity. The synthetic dependency and telemetry cases in the console use shorter decision trees. The following table retains the wider targets, including cloud and observability work beyond these examples.

| Deliverable | Target scope | Required outcome |
|---|---|---|
| Hybrid cloud | AWS, Azure and GCP networking, IAM, secrets, regions, load balancing, storage, managed services and cost. | Service survives a zone failure only if the model retains sufficient capacity and critical dependencies. |
| Kubernetes | Workloads, probes, RBAC, networking, quotas, storage, affinity, scaling, KEDA, PDBs, Helm and Argo CD. | Reproduce memory exhaustion, an invalid image, a full volume and loss of quorum. Fixing a probe must leave data loss unresolved. |
| DevSecOps | CI/CD, GitOps, IaC, SBOM, SAST, SCA, image scanning, signing, policies and canary or blue-green deployments. | Halt an incompatible rollout, restore the previous revision and verify that no orders were duplicated. |
| Observability | Correlate logs, traces and metrics for resources, connections, queues, latency, p50/p95/p99, SLOs and error budgets. | Trace a request through the gateway, pod and database using one identifier. Missing telemetry must never imply a healthy service. |
| Continuity | Conditional and simultaneous events, limited staffing, regional failures, corruption, defective backups, replication, certificates, DNS, graceful degradation and failback. | Compare two plans using the same seed. Record downtime intervals, RTO, RPO, losses, costs and the status of each write. Block any promotion that would leave two active writers. |

## Team decision evidence

Exercise participants can record the reason for a decision in collaborative incidents. The server captures the actor and effective role when the event occurs. Review the timeline and printable report for ownership and rationale. The [scaled patch exercise](P2-formacion.md) also models loss of a redundant peer before a maintenance change. These simulations do not change the live controller configuration.

## Acceptance test

Run the same scenario twice with a network partition between data centers, a lagging replica, partial loss of metrics and pressure from management. Issue a status report that identifies uncertainties, decide whether to activate disaster recovery and demonstrate reconciliation during failback. Compare predictions with observations from a disposable environment and document discrepancies. Measure load and validate CNI behavior against the [release acceptance criteria](../../release-acceptance.md).
