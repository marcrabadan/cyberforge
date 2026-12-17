# P4 · Distributed services, continuity and chaos

**Proposed owners** · SRE, platform, database administration and architecture teams. This phase requires [P0](P0-estado.md), [P1](P1-operaciones.md) and the metrics from [P2](P2-formacion.md). It covers sections 11–14.

The website simulates degraded service across a distributed system and a crisis with nine milestones. Each decision advances the clock. Costs are fictional and the rules cover a limited set of outcomes. CyberForge’s existing Kubernetes deployment and synthetic Jobs support product operations. Exercises for administering an arbitrary cluster remain open.

| Deliverable | Remaining scope | Required outcome |
|---|---|---|
| Hybrid cloud | AWS, Azure and GCP networking, IAM, secrets, regions, load balancing, storage, managed services and cost. | Service survives a zone failure only if the model retains sufficient capacity and critical dependencies. |
| Kubernetes | Workloads, probes, RBAC, networking, quotas, storage, affinity, scaling, KEDA, PDBs, Helm and Argo CD. | Reproduce memory exhaustion, an invalid image, a full volume and loss of quorum. Fixing a probe must leave data loss unresolved. |
| DevSecOps | CI/CD, GitOps, IaC, SBOM, SAST, SCA, image scanning, signing, policies and canary or blue-green deployments. | Halt an incompatible rollout, restore the previous revision and verify that no orders were duplicated. |
| Observability | Correlate logs, traces and metrics for resources, connections, queues, latency, p50/p95/p99, SLOs and error budgets. | Trace a request through the gateway, pod and database using one identifier. Missing telemetry must never imply a healthy service. |
| Continuity | Conditional and simultaneous events, limited staffing, regional failures, corruption, defective backups, replication, certificates, DNS, graceful degradation and failback. | Compare two plans using the same seed. Record downtime intervals, RTO, RPO, losses, costs and the status of each write. Block any promotion that would leave two active writers. |

## Acceptance test

Run the same scenario twice with a network partition between data centers, a lagging replica, partial loss of metrics and pressure from management. Issue a status report that identifies uncertainties, decide whether to activate disaster recovery and demonstrate reconciliation during failback. Compare predictions with observations from a disposable environment and document discrepancies. Measure load and validate CNI behavior against the [release acceptance criteria](../../release-acceptance.md).
