# ADR-0014: Engine contract and capability registry

**Status:** Proposed (new in the corrective review) · **Date:** 2026-12-02

## Context
The architecture must support additional simulation and emulation engines (L2, service configuration, capacity, packet-level external simulators, lab backends) **without replacing the unified infrastructure model**, and without leaking engine-specific types into the domain or API. The first draft wired Batfish directly into validation checks.

## Decision
Every engine implements one contract (Python protocol in `engines/contract.py`):

```python
class Engine(Protocol):
    def descriptor(self) -> EngineDescriptor: ...
        # name, version (or image digest), fidelity levels, determinism class
        # (deterministic | seeded | observational), capability coverage
        # [(capability_id, question_kind, vendor_profiles | "*")], required inputs,
        # resource class, isolation class, availability (configured / healthy)
    def plan(self, request: EngineRequest, view: ModelView) -> EnginePlan: ...
        # pure preflight: per question → answerable | not_evaluated(reason); coverage; cost estimate
    def execute(self, plan: EnginePlan, ctx: ExecutionContext) -> EngineResult: ...
        # normalized result types only, plus envelope fragments
        # (assumptions, unknowns, coverage, engine version)
```

- **ModelView** is a read-only projection of a manifest. Engines never write the model. F4/F5 engines return **Observations**, which a user may promote into the model only through a change set with provenance `observed:` or `emulated:`.
- **Normalized result types** (`FlowVerdict`, `PathTrace`, `FilterDiff`, `SessionStatus`, `RouteDiff`, `L2Domain`, `StpState`, `ResolutionResult`, `LinkUtilization`, `EntityState`, `Interval`, `SimEvent`, `Observation`) are the only cross-engine currency.
- **Capability registry:** maps `(capability_id, question_kind)` to the engines that can answer it, with fidelity. The orchestrator selects per profile policy (`min_fidelity`, `prefer`). Missing coverage becomes `NOT_EVALUATED` at preflight (SIMULATION_FIDELITY §5.3).
- **Execution classes:** `in-process` (F0/F1/F3, in-house F2 engines); `service` (Batfish, external simulators); `lab` (lab runner backends, ADR-0007). The worker dispatches by class. The API never calls engines.
- **Contract tests:** every engine ships a conformance suite (determinism for its class, normalized types, envelope fragments, preflight honesty), plus its reference cases.

## Alternatives
Direct integration per engine (first draft): fast initially, but each new engine touches validation and API. A plugin RPC protocol (gRPC) for all engines: premature. In-process plus service adapters suffice; out-of-process plugins are possible later behind the same protocol.

## Consequences
+ New engines (L2, services, capacity, ns-3 adapter, lab backends) are added by registration, with no model or API change. + Preflight honesty is systematic.
− An upfront contract design in Phase 1. − Normalized types must evolve carefully (versioned schemas).

## Verification
AC-1.21 (a fake engine registered without model or API change), AC-1.16 (preflight), per-engine conformance suites.
