# Enterprise workflow validation

These are architectural desk traces on `c8352e1510e51b01e92c2378ad5bc5747f80ea2d`. Each trace follows an operator decision through the *proposed* system, names observable acceptance evidence and assesses the existing implementation separately. The numbers and times in the examples are fixture inputs. No end-to-end Phase 4 engine, customer estate, production change or user study was executed. F0 denotes declarations and static checks, F1 logical dependence, F2 configuration-derived analysis, F3 simulated time and state, F4 bounded execution, F5 imported observation. A missing fact needed by a supported question gives `UNKNOWN`. Missing applicable capability, failed execution or exhausted budget gives `NOT_EVALUATED` and an incomplete gating result unless a demonstrated failure takes precedence. [Fidelity contract](../../architecture/SIMULATION_FIDELITY.md) · [Change checks](../../architecture/CHANGE_VALIDATION.md#L106)

## A. Import an enterprise estate

**Inputs and operator.** An architect supplies scoped CMDB devices, Linux hosts and workstations, cable/VRF/VLAN records, redacted configs, service ownership, security controls and source completeness. Manually add one uncollected service, preview field conflicts and authorize a complete batch.

**Sequence and evidence.** Adapters → identity reconciliation → F0 prospective graph validation → atomic draft-to-revision transition → optional F2 parse coverage → operator acceptance of service flows. Preserve a row-level source map, change diff and rejected/unknown rows. **Acceptance.** A synthetic two-site inventory yields two same-named devices, one imported service per cluster and no deletion from a truncated authoritative export. A deliberate full decommission proposes one removal after review. RC metadata/CSV imports work for limited inputs; identity and completeness block authoritative synchronization. F2 coverage remains unavailable for unsupported vendors. [UC-01](../../product/ENTERPRISE_USE_CASES.md#L9) · [Executed two-source example](DOMAIN_MODEL_REVIEW.md)

## B. Remediate an emergency kernel vulnerability on 200 Linux servers

**Inputs and operator.** A platform lead imports per-host distro, architecture, running kernel, installed builds, advisory range/vendor status, service placement, failure domains, maintenance windows, startup checks and previous boot target. Define 100 redundant pairs with a minimum of one serving member per pair. Select a bounded wave and a rollback rule in the Workbench.

**Sequence and evidence.** F0 applicability → F1 minimum-provider checks → F3 drain, update, reboot, verify, rejoin or roll back → recompute availability on each transition. Show affected, unaffected and unknown hosts, outstanding activation, changes to redundancy and per-service intervals. **Acceptance.** For a chosen pair, a failed return of A prevents scheduling B until a worker observes a valid replacement or restoration in the scenario. An installed fix with an old active kernel cannot close remediation. Confirm actual compatibility on a representative isolated canary or with scoped F5 readback. The RC ranks candidates and simulates individual outages. A wave solver, activation contract (DOM-03) and F3 runtime remain proposed. [Fleet trace](../../product/ENTERPRISE_USE_CASES.md#L85) · [RC patch plan](../../../cyberforge/training.py#L66)

## C. Replace a core switch across vendors

**Inputs and operator.** Map old to new chassis, physical ports, speeds/media, trunks, native and allowed VLANs, gateway/SVI, aggregate membership, zones and security policies. Review link evidence from both ends. Retire unused ports explicitly.

**Sequence and evidence.** Candidate mapping → F0 port/cable/profile fit → F2 per-VLAN domains and supported forwarding/policy → F1 service effects → optional F3 cutover. Report unmapped live endpoints, split broadcast domains, preserved paths, unknown control-plane features and temporary loss during replacement. **Acceptance.** Remove one required VLAN from a trunk. An independent port/VLAN ledger must agree that its service loses connectivity while another VLAN remains connected. In a redundant topology with unsupported STP or vendor-specific link aggregation, decline a positive path guarantee. RC records assets/links. A cross-vendor hardware/configuration model and calibrated subset are prerequisites for this workflow. [Fit and limits](../../architecture/NETWORK_SIMULATION.md#L85) · [L2 and profile registry](../../architecture/DEVICE_CAPABILITY_MODEL.md#L18)

## D. Replace an enterprise router

**Inputs and operator.** Supply interface and subinterface correspondence, IP/VRF assignments, physical adjacency, OSPF areas or BGP peer settings, route policy, NAT where present, and required service flow pairs. Confirm intended changed and preserved prefixes before running.

**Sequence and evidence.** F0 correspondence/parse check → F2 L2 attachment → L3 route, session, NAT and flow comparison → service requirements → optional F3 timed interruption. Report before/after route, next hop, translation and reverse-path evidence. **Acceptance.** An independent route table or isolated reference peer confirms expected next hops for two prefixes. An omitted advertised prefix identifies its own failed service. Unknown route-policy syntax or missing NAT return-path semantics must prevent clearance of the affected flow. RC BGP metadata checks can flag risky declarations. Cross-vendor behavioral validation needs calibrated vendor/profile cases. [UC-02](../../product/ENTERPRISE_USE_CASES.md#L29) · [Current BGP rules](../../../cyberforge/designer.py#L127)

## E. Migrate a firewall

**Inputs and operator.** Select base/candidate redacted configs, interface/zone mappings, ACL order, translation stage, direction/address family and required/forbidden flow intent. A security architect approves the intended service matrix for the fixture.

**Sequence and evidence.** F0 coverage → F2 differential reachability with post-/pre-translation tuple and rule witness → F1 business impact → report. Evaluate both newly permitted and newly denied traffic. **Acceptance.** In an isolated three-zone reference, a faithful replacement matches the independent allowed/denied matrix. A candidate that denies the required front-end service fails that invariant. A rule whose decision depends on an unsupported application identity stays unknown. Preserve the exact input revision and parse warnings. There is no running F2 migration engine in the RC. A single supported policy subset is suitable for a Phase 4 spike. [UC-04](../../product/ENTERPRISE_USE_CASES.md#L65) · [Profile example](../../architecture/CHANGE_VALIDATION.md#L83)

## F. Lose DNS or DHCP

**Inputs and operator.** Select client VLAN, resolver chain, authoritative zone, TTL/cache state, DHCP scope, available addresses, lease ages, server pair, relay and routing/firewall policy. Define a new client and an existing leased client.

**Sequence and evidence.** F2 supported relay/resolver reach → service semantics if available → F3 provider outage/failover and expiry → F1 effect on a named app transaction. Report renewal, fresh lease acquisition, cold lookup and cached lookup separately with an assumption for every timer. **Acceptance.** With both DHCP servers down, the new client cannot receive a fresh lease, while a valid existing lease can remain usable during the fixture interval. A cache miss with no reachable resolver fails; lack of cache/lease facts yields unknown. RC supports logical service outage and a single fixed DNS fixture. Full service behavior belongs after the initial reachability slice. [DNS/DHCP planned tiers](../../architecture/DEVICE_CAPABILITY_MODEL.md#L29) · [Existing fixed DNS check](../../../cyberforge/service_lab.py#L24)

## G. Investigate and contain a compromised workstation

**Inputs and operator.** Import one authorized synthetic alert for a named workstation, a time, its user/zone, observation sources and a critical application dependency. The analyst records a hypothesis, applies a simulated containment action, and authorizes restoration after review.

**Sequence and evidence.** Record operator-supplied initial state → F2 assess declared permitted paths → F3 process containment and control-state changes → produce source-labeled investigation timeline → compare before and after recovery. Keep sensor availability separate from equipment availability. **Acceptance.** The fixture contains one known endpoint and an explicitly absent endpoint sensor. It must not emit a detection from that sensor. An observed alert remains attributed to its origin, a simulated event to its generating run. Unknown path or identity data must stay unknown. The RC already stores exercise notes and tagged evidence. End-to-end causal defence and sensor coverage are post-MVP proposals. [Evidence intake](../../../cyberforge/investigation.py#L28) · [Proposed response](../../product/FUNCTIONAL_REQUIREMENTS.md#L157)

## H. Recover after loss of a primary site

**Inputs and operator.** Map sites, failure domains, business transactions, dependencies on identity/storage, replication mode, protected data markers, recovery copies, procedure timings and RTO/RPO targets. Inject loss of the primary site, then choose the authorized recovery plan.

**Sequence and evidence.** F1 disable colocated providers/copies → F3 schedule prerequisites and restores → evaluate service and data objectives separately → associate F5 restoration evidence with the same version and scope. **Acceptance.** A standby that responds after 30 minutes yet has a marker 45 minutes older than a 15-minute RPO cannot satisfy the data objective. Missing copy timestamp yields unknown. Record an independent restored marker and business transaction before claiming measured recovery. RC checkpoints contain logical failed-asset sets. Current CyberForge DB backup tests protect CyberForge itself. Modeled DR and calibrated targets await a future increment. [Plan and explicit limits](../../product/ENTERPRISE_USE_CASES.md#L133) · [RC checkpoints](../../../cyberforge/api.py#L811)

## I. Fail a firmware upgrade

**Inputs and operator.** Supply an HA pair, active/standby roles, current/candidate images, boot selection, config synchronization evidence, declared failover and rollback times, service minimum and port capacity. Inject a failed boot only for the upgrading member.

**Sequence and evidence.** F3 drain/upgrade → boot fails → peer assumes role under a stated timer → F2 evaluate peer configuration → F1 service interval → F3 rollback/rejoin or replace. Show each causal transition, reduced redundancy and the active image. **Acceptance.** Alone on the standby the service must retain at most its modeled capabilities. Missing session state or capacity leaves corresponding guarantees unknown. Rolling back must restore the prior image/intent and require verification before rejoining the pool. RC firmware fields and outage links provide descriptive inputs. Predicting a vendor defect or actual outage time requires separate evidence; simulator feasibility is conditional. [Lifecycle](../../architecture/DEVICE_CAPABILITY_MODEL.md#L42) · [UC-06](../../product/ENTERPRISE_USE_CASES.md#L102)

## J. Compare alternative architectures

**Inputs and operator.** Build A/B branches against the same business services, traffic demand and test scenarios. Enter failure domains, policy, capacity limits and separately sourced cost estimates with period/currency. Specify the operational measures of interest, e.g. number of manual cutover steps or independently managed components.

**Sequence and evidence.** For each candidate use the same pinned F1/F2/F3 questions, fail each reference component, compare availability intervals and policy exposure. Keep declared cost, capacity and operational complexity separate. **Acceptance.** A/B with equal service definitions can be compared on the specified objective. A missing demand, unpriced component or changed denominator must suppress that delta and explain why. RC supports limited snapshot comparison, while configuration effects, cost economics and demand-driven capacity require different evidence and readiness gates. [Comparison trace](../../product/ENTERPRISE_USE_CASES.md#L164) · [Actual comparison rule](../../../cyberforge/resilience.py#L48)

## K. Combine a network failure, service outage and maintenance

**Inputs and operator.** Create one revision with two app providers, two resolvers and two eligible paths. Schedule a trunk loss at t=5, resolver loss at t=6 and a maintenance interval on the surviving app provider at t=7–12 (declared fixture minutes). Compare individual and combined cases.

**Sequence and evidence.** F3 orders transitions on one timeline → recompute affected L2/L3 state → evaluate DNS and per-provider flow terms → F1 solve service availability at the event boundary → emit one causal interval. **Acceptance.** Hand-tabulate working provider/path combinations for each boundary and compare the combined result. Reordering delivery of otherwise identical events must preserve the specified ordering rule. Missing F2 or DNS semantics makes the affected interval uncertain/incomplete. Recovery must close exactly the resolved interval. RC supports multiple initial failed IDs and authored decisions; coordinated service timing, consistent intermediate state and capacity remain unproven. [Combined trace](../../product/ENTERPRISE_USE_CASES.md#L174) · [Coupling contract](../../architecture/CHANGE_VALIDATION.md#L110)

## L. Run a custom professional training scenario

**Inputs and operator.** An instructor chooses an isolated model revision, scope and redacted configuration, roles, benign outage injects, service objectives and rubric. A trainee inspects evidence, drafts a restorative configuration or placement change and requests validation. Keep the exercise branch private.

**Sequence and evidence.** F0 validate authoring and artifact permissions → F1/F2 establish initial state → F3 inject and step → record trainee decisions and calculate objectives from state → debrief with evidence provenance. Optional F4 covers only the named isolated fixture. **Acceptance.** Two different legitimate paths to restore the same service satisfy the recovery objective. Merely choosing the expected answer with a broken service does not. Replaying a checkpoint preserves pre-branch evidence and does not change the original estate. RC supports authored choices, investigation notes and revision-checked incident decisions; configuration-driven scoring is proposed for Increment 7. [Training proposal](../../product/ENTERPRISE_USE_CASES.md#L197) · [Existing decision path](../../../cyberforge/incidents.py#L46)

## M. Fail a software or service update

**Inputs and operator.** Supply application build/image, runtime and library dependency versions, data schema version, declared compatibility rule, failure criterion and rollback asset. Include a candidate that updates the DB schema as well as a stateless image-only case.

**Sequence and evidence.** F0 check explicit version constraints → F3 stop/drain, update, start and assess health → F1 propagate to dependents → attach scoped F4 canary or F5 application transaction where available. **Acceptance.** A known declared mismatch must block its compatibility check. Missing knowledge of the vendor binary must remain unknown. Reverting an application image after a one-way data migration does not prove service recovery. Require reversible schema evidence or restore a matching data version and repeat the transaction. RC imports software/SBOM facts. Declared constraint evaluation and real test evidence are later capabilities. [Compatibility entity](../../architecture/INFRASTRUCTURE_DOMAIN_MODEL.md#L75) · [Acceptance for external evidence](../../testing/ACCEPTANCE_CRITERIA.md#L151)

## N. Migrate infrastructure between environments

**Inputs and operator.** Choose a physical/VM-hosted application, its database, identity provider, storage and required flows. Build a containerized or cloud candidate with account/network scope, route tables/security groups, hybrid gateway, identity mappings, migration windows and data movement assumptions.

**Sequence and evidence.** Import + F0 reconcile source/target identities and placement → F1 dependency comparison → F2 network/security checks on supported provider profiles → F3 cutover and rollback → record transaction and data evidence. Maintain old/new entities concurrently until the cutover decision. **Acceptance.** A candidate with the sole hybrid gateway down loses the remote directory dependency. An unsupported cloud forwarding profile returns `NOT_EVALUATED` for connectivity, even if logical placement passes. Require evidence for identity, freshness and data continuity before declaring migration success. RC extracts selected Terraform resource addresses and explicit edges. Cross-cloud equivalence, real platform scheduling and application portability are future, conditional questions. [Hybrid model](../../architecture/INFRASTRUCTURE_DOMAIN_MODEL.md#L118) · [Cloud test gate](../../testing/ACCEPTANCE_CRITERIA.md#L135) · [RC importer](../../../cyberforge/iac.py#L70)
