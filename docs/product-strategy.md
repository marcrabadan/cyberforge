# CyberForge product strategy and experience review

Date: 2026-11-27. Scope: repository at `feature/production-hardening` (1.0.0-rc.1).
Evidence labels used throughout: **Verified** (observed in the repository, in a measurement, or on a cited public page), **Inferred** (reasoning from verified facts), **Hypothesis** (needs validation with real users). No user interviews, customer feedback or usage data exist for this product, so nothing here establishes product-market fit, demand or willingness to pay.

## 1. Product assessment

**What exists (Verified, repository).** A self-hosted FastAPI service with roughly 70 API endpoints and a framework-free browser console. Capabilities fall into four groups:

| Group | Capabilities |
| --- | --- |
| Model | CSV asset and dependency import, software components, offline IaC import (Kubernetes, Compose, Terraform plan, Ansible), visual model editor, immutable snapshots |
| Exposure | Exact-version advisory matching, NVD / CISA KEV / FIRST EPSS lookups for a typed CVE, opt-in OSV package correlation, patch impact plan |
| Impact | Dependency failure propagation, exhaustive single-failure assessment, baseline-vs-candidate comparison with declared alternatives, scheduled resilience regression checks, rule-based architecture review |
| Rehearsal | 26 incident-command scenarios (6 sector-specific), 8 recovery labs (optionally real synthetic Kubernetes workloads), 3 decision missions, 5 quick drills, collaborative roles, SOC evidence workspace, scenario authoring (manual or AI-drafted with review), a versioned lab SDK, learning paths and competency reports |
| Platform | Multi-tenant RBAC, OIDC and browser SSO, SCIM, signed webhooks, audit, Prometheus/OTLP, Helm, signed releases |

**Maturity (Verified).** Release candidate with strong engineering discipline (versioned migrations, supply-chain gates, real-IdP browser tests) and no recorded users. The roadmap shows 19 feature increments (P0 to P19) delivered without user validation between them.

**Core problem found (Verified, measured).** Breadth had outrun the experience. Before this change the console was four tabs containing 24 permanently expanded panels, 15 raw JSON output blocks and pages up to 3,509 px tall. The most valuable result, the blast radius of an outage, was the last panel on the longest page and printed as JSON. Exposure, impact and rehearsal were never connected. Finding a vulnerability, seeing what it could take down and rehearsing that incident took manual selections across three tabs. There was no guided first run, no sample data and no human-readable evidence output.

## 2. Market and competitive analysis

Research was carried out on 2026-11-27 with web search and page fetches. Reddit, G2, Gartner Peer Insights and Dark Reading blocked automated access, so independent user reviews are thin. Almost every competitor claim below is the vendor's own description of its product.

| Category | Examples (Verified on vendor pages unless noted) | What they do well | Gap relative to CyberForge's loop (Inferred) |
| --- | --- | --- | --- |
| Tabletop and crisis simulation | Immersive Crisis Sim, Hack The Box Crisis Control, TryHackMe Tabletop, Conducttr, Cyberbit, Cytactic; free CISA CTEP, NCSC Exercise in a Box, Backdoors & Breaches | Polished scenario libraries, facilitation, after-action reports pitched as audit evidence | They tailor scenarios from prompts or uploaded playbooks, not from a computed model of how the customer's systems depend on each other. Conducttr's on-premises edition is not for corporate use. |
| Cyber ranges | Cyberbit (acquired RangeForce 2025-09-23), SimSpace, Cloud Range, HTB Threat Range, CybExer, Uptime Labs | High-fidelity hands-on environments | Expensive and heavy. SimSpace's network "digital twin" is the closest commercial analogue to CyberForge's design comparison. |
| Exposure management and attack paths | Tenable One, XM Cyber, Wiz, Axonius, runZero | Live discovery, attack paths, choke points, prioritization by critical assets | They compute paths but do not rehearse people or produce exercise evidence. Most are SaaS. runZero's self-hosted console costs extra. |
| Business-impact and dependency mapping | ServiceNow Service Mapping, Fusion Risk Management, Cutover | Service models, impact tolerances, DORA mapping | Enterprise suites. Not tied to vulnerability exposure or hands-on rehearsal. |
| Open source | OpenAEV (Filigran), INJECT (Masaryk University), KYPO/CyberRangeCZ, Ludus, DefectDojo, Dependency-Track | Free, self-hosted | OpenAEV and INJECT run exercises, but their public pages show no dependency or blast-radius modeling (absence of evidence, not proof). |

**Market drivers (Verified against official text).**
- **DORA (EU) 2022/2554**, applied from 17 January 2025, requires several things that map directly onto the CyberForge loop:
  - Art. 8(4): map information and ICT assets "and the links and interdependencies".
  - Art. 11(6): test ICT business continuity and response and recovery plans.
  - Art. 24(6): test at least yearly the systems that support critical or important functions.
  - Art. 25(1): use scenario-based tests.
- **NIS2 (EU) 2022/2555** applies from 18 October 2024.
  - Art. 21(2)(c) requires business continuity and crisis management.
  - Art. 21(2)(f) requires procedures to assess the effectiveness of risk-management measures.
  - Art. 20(2) requires management-body training.
- **ECB 2024 cyber resilience stress test** (press release 2024-07-26) told banks to meet their own recovery objectives and to assess dependencies on critical third parties.
- **UK FCA/PRA operational resilience:** the transition ended 2025-03-31 and requires mapping and scenario testing of important business services.
- **US NYDFS 23 NYCRR 500.16:** annual testing of incident-response and BCDR plans.

**Reported pain points (thin evidence).**
- A CSO Online article (2026-06-02) quotes practitioners saying generic tabletop scenarios "build false confidence", and leaders cannot tell whether the response plan works.
- Coalfire (2025-12-02) describes a gap between playbooks and real incidents.
- Vendors now market "audit-ready" exercise reports (HTB, TryHackMe, Immersive). Inferred: buyers are asking for evidence.

**Established UX conventions (Verified on product pages and docs).**
- Exercise tools follow: library → setup → run with timed injects → debrief → after-action report with an improvement plan. CISA CTEP ships an After-Action Report / Improvement Plan template.
- Exposure tools follow: critical assets → paths and choke points → remediation → confirmation.

The sources list is at the end.

## 3. Evidence and research limitations

- No interviews, usability sessions, telemetry or pilot data exist. Every persona, pain point and differentiator below is a hypothesis until tested.
- Competitor capabilities come from public marketing pages and documentation, not hands-on evaluation.
- Usability measurements in section 10 come from automated browser runs on a fictional 15-asset environment, not from people.
- Pricing anchors seen: Conducttr publishes £11,950–£25,725 a year; runZero's platform starts at $5,000. These are not CyberForge price recommendations.

## 4. Target users and their needs (proto-personas, hypotheses)

| Role | Job to be done | Decisions they need to make | What would make them return |
| --- | --- | --- | --- |
| Resilience or security architect at a mid-size regulated firm (primary user) | "Show me what breaks if X fails or must be patched, and prove we have tested our response." | Patch order, maintenance windows, where to add redundancy, which scenarios to exercise | A current model, a remediation queue ranked with business impact, and evidence that satisfies DORA/NIS2 reviewers |
| Consultant or MSSP running NIS2/DORA exercises for clients (primary buyer hypothesis) | "Run a credible exercise on each client's real topology with less preparation, and hand over a report." | Scenario choice, facilitation, findings for the client | Multi-tenant projects, reusable scenarios (SDK), a report they can brand and deliver |
| SOC or incident lead (secondary) | "Rehearse the team on our systems, not generic ones, and see where we are weak." | Containment and recovery order, evidence handling | Scored exercises, team roles, competency trends |
| CISO or compliance owner (decision-maker, rarely a daily user) | "Can I show the board and supervisors that we test resilience?" | Budget and risk acceptance | A readiness report with stated limitations |

**Mistakes with significant consequences** (Inferred from the domain):
- Patching or failing over a component without knowing its dependents.
- Trusting a blast radius that ignores redundancy, which gives false alarms.
- Treating illustrative control mappings as compliance.

## 5. Feature evaluation matrix

| Capability | Decision | Rationale and action taken |
| --- | --- | --- |
| Asset and dependency CSV import | IMPROVE | **Done:** readable validation, templates, the deep-inventory columns and CSV export for spreadsheet round trips. Next: connectors (section 8). |
| Software components and opt-in OSV correlation | KEEP | Privacy-preserving by design (public flag plus explicit consent), which suits self-hosted buyers. |
| Advisory JSON import | IMPROVE | Hand-written JSON is a barrier. Next: CSAF/VEX or CPE-based import. |
| Single CVE lookup (NVD/KEV/EPSS) | IMPROVE, then MERGE | **Done:** readable verdict with KEV, EPSS and CVSS badges. Next: enrich every queue candidate automatically instead of one-off lookups. |
| Patch impact plan and findings table | REDESIGN | **Done:** a remediation queue showing each candidate with its blast radius, known-exploited flag and fix availability, ordered by risk score or blast radius, with one-click "Show blast radius" and "Rehearse incident". |
| Topology graph | REDESIGN | **Done:** dependents ordered left of prerequisites, outage overlay (failed, affected, propagation edges), fits the container, state not shown by color alone. |
| Impact simulation | REDESIGN | **Done:** a plain-language verdict, an affected-assets table with failure paths, and the same result drawn on the map. |
| Redundancy in the main model | ADD | **Done** (follow-up request): `depends_on` links take an optional redundancy group, and a dependent fails only when every member of a group fails. One engine serves simulation, the patch plan, incidents, drills, single-failure scoring, comparison and regression. Simulations list dependents running on reduced redundancy. The architecture review flags groups whose members share a prerequisite (common-mode failure). Data without groups behaves exactly as before. |
| Deep inventory (systems, network and software perspectives) | ADD | **Done** (follow-up request).
| Vulnerability-oriented inventory (follow-up request) | ADD | **Done.** A security profile for each asset type, and a software inventory per asset from SBOMs (CycloneDX or SPDX) or installed-software lists.
  - **Detection:** local advisories match installed software and packages and know about patches. OSV checks use the batch API for language and Debian, Ubuntu or Alpine OS packages, opt-in and public-only.
  - **Prevention:** checks for management exposure, SNMP, BGP session security, unpinned images, missing SBOMs, overdue patches, endpoint hygiene, and exposed vulnerable assets. |
  - **Model:** 21 asset types in five layers. Placement (`runs_on`) and network attachment (`attached_to`) propagate failures like dependencies. Assets gain environment, site, owner, IP or subnet, VLAN, and software and version.
  - **Rules:** hosts must be able to host, attachments must point to segments, several hosts need a redundancy group, and placement loops are rejected.
  - **Workbench:** a type-aware editor, a "where it runs" tree, data-quality filters, a layered topology and lab actions on every asset.
  - **Exposure and review:** software advisories now match, and a new review rule flags software with no host. |
| Snapshots | SIMPLIFY | **Done:** actions that need a snapshot use the latest one, or create one and say so. |
| Single-point-of-failure assessment | KEEP, VALIDATE | Valuable, but the score mixes topology with declared-control lower bounds. The sample scores very low only because no controls are declared. Show the two separately. |
| Design comparison and regression checks | KEEP (collapsed) | Plausibly a unique differentiator ("resilience regression"). The JSON alternatives field is expert-only; a UI for it is P2. |
| Visual model editor (drag-and-drop canvas) | REPLACE | **Done** (follow-up request): replaced by the inventory workbench below. Free-form positions did not express where things run, and one form served every asset type. |
| Incident command (26 scenarios) | KEEP | This is the rehearsal core. The custom scenario on your own snapshot is the differentiating mode. |
| Missions, recovery labs, quick drills | MERGE | Five separate launchers. **Done:** one searchable exercise library with format, sector and "Your model" filters that launches the existing runners. |
| Quick drills | VALIDATE (candidate REMOVE) | One multiple-choice question with obviously wrong options such as "Delete evidence". Little instructional value. Removal needs owner approval, so they were not removed. |
| Kubernetes recovery labs, protocol lab, connected range | VALIDATE | High maintenance cost. Buyer value over logical simulation is unproven. Keep optional. |
| SOC investigation workspace | KEEP | Placed next to the incident runner it belongs to. |
| Offline file/EML/behavior triage | VALIDATE (candidate REMOVE) | Commodity functionality, off the core loop. Moved into a collapsed tool. |
| AI mentor, AI scenario drafting | VALIDATE | Generic. Sovereignty-minded buyers reject sending infrastructure data to US model providers, so self-hosted Ollama should be the documented default. |
| Lab SDK, scenario studio | KEEP | Needed for the consultancy and MSSP segment. |
| Learning paths, competency | KEEP | Supports the management and staff training duties in DORA and NIS2. |
| Control evidence (6 frameworks) | IMPROVE or narrow | "Illustrative" mappings will not satisfy auditors. Either map CyberForge outputs (simulations, exercises) to specific DORA/NIS2 articles as evidence, or deprioritize. |
| Readiness report | ADD | **Done:** printable, human-readable evidence of model, exposure, single points of failure, exercises and limitations. This is table stakes in the category. |
| Guided start and sample environment | ADD | **Done:** a five-step path driven by real project state, plus ten example environments from a single web server (5 assets) to a multi-region platform (33 assets). They use real products, versions, image digests and CVEs verified against NVD, CISA KEV and the Microsoft Security Update Guide, with fictional companies and addresses; every exercise is checked against the simulator in tests. |
| After-action improvement tracking | ADD (P1) | Debrief gaps should become owned actions that are re-tested, as in the HSEEP AAR/IP convention. |

## 6. Positioning

**For** resilience and security architects in mid-size regulated organizations, and the consultancies that exercise them, **who** must show they understand ICT interdependencies and test their response, **CyberForge is** a self-hosted resilience workbench **that** connects your own dependency model to vulnerability exposure, outage blast radius and scored incident rehearsal, then exports the evidence. **Unlike** tabletop platforms, it rehearses on a computed model of your systems rather than a prompt. **Unlike** exposure platforms, it rehearses the people. **Unlike** BIA suites, it is light enough to run on a laptop or a single cluster.

- **Table stakes it meets:** an exercise library, scoring, roles, a printable report, SSO, multi-tenancy, self-hosting.
- **Table stakes it lacks:** live asset discovery or CMDB connectors, a content library comparable to commercial vendors, independent reviews or references.
- **Differentiators (Hypotheses):**
  - The loop from a dependency model through blast radius to rehearsal on the same model and then evidence.
  - Resilience regression checks.
  - Privacy-preserving exposure enrichment.
  - Self-hosting with no data export.
- **Where evidence is insufficient:** I could not establish that buyers will choose a model-driven exercise over a polished generic one, or that model upkeep is acceptable. Both are the first things to test.

## 7. UX strategy

- **Navigation follows the work, not the code.**
  - Home, then three groups: Understand (Infrastructure, Exposure, Impact), Rehearse (Exercises, Readiness) and Prove (Governance).
  - Sections are deep-linkable (`#/impact`) and the back button works.
  - The sign-in screen is separate from the workspace.
- **Immediately visible:** project state, the next step, top exposure with its reach, and recent exercises. Rarely used tools (IaC, the visual editor, design comparison, regression checks, SDK, AI, triage) are collapsed but one click away, and navigation opens them when needed.
- **Visual language:** control-room high-performance HMI conventions (ISA-101).
  - Surfaces stay neutral. Color appears only for abnormal or actionable state: failed, affected, known exploited, needs attention.
  - State is always shown by shape and text as well, never by color alone.
  - DIN-style headings and tabular numerals. Light and dark themes from one token set.
  - This suits operational buyers better than the generic dark cyber style, and it makes the blast radius the visual focus.
- **Density:** medium-high, for professional users. Each row carries a score, the affected asset, its reach, badges and actions.
- **Safeguards kept:** consent checkboxes for every external lookup or AI call, explicit confirmation for access policy changes, and stated limitations on every computed result.
- **Familiar patterns adopted:**
  - From exposure tools: a remediation queue ranked with business context.
  - From exercise tools: library → run → debrief → report.
- **Innovation (Hypothesis, to be measured):** one-click movement between a vulnerability, its blast radius and an incident rehearsed on that same asset.

## 8. Prioritized roadmap

Validated means supported by repository facts or regulation text. Experimental means a hypothesis to test with users first.

| Priority | Item | Basis |
| --- | --- | --- |
| P0 (done here) | Information architecture, guided start, readable results, remediation queue with blast radius, map overlay, exercise library, readiness report, sample environment, accessibility fixes | Validated: measured usability defects |
| P0 (next) | Usability test with 5 target users (section 12) before further features | Required to validate everything below |
| Done (follow-up) | Redundancy groups in the main model, with reduced-redundancy reporting and a common-mode check | Validated: a correctness and credibility gap |
| P1 | Automatic KEV and EPSS enrichment of queue candidates, and CSAF/VEX advisory import | Validated: manual JSON authoring blocks real use |
| P1 | Inventory connectors: CSV from ServiceNow CMDB, runZero export, Terraform state, Kubernetes API (read-only) | Inferred from research: staleness of CSV models is a rejection reason |
| P1 | After-action improvement plan: debrief gaps become owned actions that are re-tested | Validated convention (CISA HSEEP AAR/IP) |
| P2 | Map DORA Art. 8, 11, 24–25 and NIS2 Art. 21 evidence to CyberForge outputs, replacing generic "illustrative" control lists | Experimental: confirm with an auditor or consultant first |
| P2 | A single exercise run view replacing four runner panels | Inferred: Exercises is still the longest section |
| P1 | Infer placement from imports: Kubernetes workloads to their cluster, Compose services to a host, VMs from hypervisor exports | Inferred: placement is now the core of realistic cascades, and entering it by hand does not scale |
| P2 | Import from NetBox (devices, virtual machines, clusters, prefixes and VLANs) and CMDB exports | Inferred: NetBox's model maps directly onto the new layers |
| P1 | Live collectors (opt-in agents or read-only APIs) for installed software, patches and BGP state, so the inventory stays current without manual imports | Inferred: SBOMs and patch lists go stale quickly |
| P2 | End-of-life detection for OS and runtimes (for example from endoflife.date), and VEX statements to mark candidates not affected | Inferred: buyers report alert fatigue from version-only matching |
| P2 | Design comparison UI for redundancy what-ifs instead of JSON | Inferred |
| P2 | Capacity-aware redundancy (N of M members required) and partial degradation states | Inferred: the current any-of model assumes surviving members carry the full load |
| P3 | Report branding and PDF export for consultancies, live collaborative facilitation, scenario injects driven by the model's dependency paths | Experimental |
| Candidates to remove (need approval) | Quick drills, offline evidence triage, possibly the protocol lab | Low value relative to maintenance cost (Inferred) |

## 9. Implemented improvements

All changes are in the browser console except one stale server string. No API, data model or permission behavior changed.

- `cyberforge/static/index.html`
  - Rewritten information architecture.
  - All 193 existing element IDs preserved except the four old section containers.
  - Every form control is labeled.
- `cyberforge/static/style.css`: a token-based light and dark theme following HMI state colors, responsive down to 390 px, and print styles for the report.
- `cyberforge/static/app.js`
  - Navigation with hash routing and focus management, and the sign-in gate (Enter to connect, sign out).
  - Readable rendering of every API result, with the raw JSON kept behind a disclosure.
  - Import validation summaries, the blast-radius verdict with failure paths, and CVE and OSV verdicts.
  - Readable timelines.
- `cyberforge/static/graph.js`: layered zones, outage overlay, accessible node names, fits the container.
- `cyberforge/static/console.js` (new): the Home readiness checklist and metrics, the remediation queue, the exercise library, the sample loader and the readiness report. It uses only existing endpoints, and every number comes from project data.
- `cyberforge/static/advanced.js`, `enterprise.js`, `governance.js`: hooks for the library and Home, readable snapshot labels, a themed editor canvas.
- `cyberforge/static/samples/`: CSV and JSON templates and the ten example environments, generated by `scripts/build_samples.py` from `scripts/samples/`.
- `cyberforge/api.py`: the report limitation said "Development alpha"; it now says "Release candidate".
- Redundancy groups (follow-up request):
  - `cyberforge/core.py`: the optional `group` on relationships, CSV validation with row-level errors, and a single propagation engine that reports exhausted and reduced redundancy.
  - `resilience.py`: model groups combined with the existing what-if alternatives, with the same validation contract as before.
  - `designer.py`: design saves validated through the same rules, plus the new `shared-prerequisite` review rule.
  - `iac.py`: merges dedupe by link, so an existing group is preserved.
  - `training.py`: patch-plan rows list dependents kept up by redundancy.
  - `api.py`: the design model accepts `group`.
  - Console: a dependencies table, an optional second failure, map styles for redundant links and reduced redundancy, a group field in the visual editor, queue advice to patch one member at a time, and redundancy coverage in the readiness report. The architecture review now sorts by severity.
- `scripts/browser_e2e.py`: updated for the new navigation, with coverage for the new flows. `.github/workflows/ci.yml` now syntax-checks `console.js`.

## 10. Functional and visual validation

**Measured, using automated runs on a local development server:**

| Check | Result |
| --- | --- |
| Python unit and API tests | 91 run, all pass (3 skipped, as before the change). That is the 57 existing tests plus 34 new: redundancy, review fixes, IaC examples, and deep-inventory validation, normalization, placement rules and loops, cascades, review rules and API. |
| Independent code review (separate agent, given the code but not my conclusions) | Found 1 high, 4 medium and several low issues; all fixed. High: switching project while the sample loaded could write sample advisories into the other project. Medium: the common-mode check took 59.4 s on a 950-asset, 150-group model (now 0.05 s with identical findings); a new project inherited the previous project's simulation overlay; the readiness report counted grouped links as mandatory and repeated an outdated redundancy limitation; the skip link reset the current section. |
| Second independent review (deep inventory) | Found 1 high, 4 medium and several low issues; all fixed. High: the editor erased fields its type form did not show. Medium: concurrent edits were silently overwritten, a project switch during a save could write to the wrong project, previously valid CSV files were rejected, and some labels were misleading. Browser tests now cover field preservation and edit conflicts. |
| Chromium E2E (`scripts/browser_e2e.py`) | Passes. It covers every previous flow plus sign-in with Enter, import validation errors, simulation and map overlay, library launch, "Your model" filter, sample load, the remediation queue, "Show blast radius", "Rehearse incident", redundancy (one member absorbed, both members failing, the dependencies table, the common-mode finding), report build, skip-link focus, clean state for a new project, and back navigation. |
| axe-core WCAG 2.1 A/AA scan of all 7 sections plus sign-in, light and dark | 0 violations after one fix (map node accessible names) |
| Horizontal overflow at 390 px | None (scrollWidth equals viewport) |
| Longest page | 3,509 px before (Infrastructure); 1,381 px Infrastructure and 1,342 px Impact after. Exercises is still long, at 2,762 px. |
| Raw JSON output blocks | 15 before; 0 after (raw data still available on demand) |
| Most expanded panels on one page | 10 before; 6 after, with 10 tools collapsed |
| Interactions from sign-in to a rendered blast radius | Sample data: 7 (token, Enter, name, create, load sample, open Exposure, "Show blast radius"). Before the change there was no sample data. Own CSV files: about 13 before and after. The gain there is guidance and a readable result, not fewer clicks. |
| Exposure → blast radius → rehearsal on the same asset | 1 click each after the change. Before, the two flows were not connected and took manual snapshot and target selection across tabs. |

**Not measured (estimates only):** time to first value with real users, task completion rate, error frequency, discoverability, screen-reader usability beyond automated rules, and performance at 1,000 assets in the browser (the map is capped at 150 visible nodes; the queue at 500 candidates by the server).

## 11. Adversarial review

- **Would users choose this over alternatives?** Unknown. A polished commercial tabletop with a large content library will beat CyberForge on content. CyberForge can win only where tying exercises to a computed model of one's own systems matters more than polish, and that is unproven.
- **Is blast radius trustworthy?** More so now. Redundancy groups remove the most visible false alarm, and the common-mode check stops redundancy from being overstated. It still assumes surviving members have full capacity and fail over instantly, and it relies on people declaring groups correctly. Capacity (N+1) and partial degradation are the next modeling gap (P2).
- **Is the product becoming too complex?** Yes, before this change. The surface is still larger than one team can maintain or users can learn. Removal candidates are listed but not removed without approval.
- **Are the differentiators decorative?** The queue-to-rehearsal link is real functionality, not decoration. Its value is a hypothesis until users try it.
- **Does the interface reflect real workflows?** It follows documented category conventions. Real workflows (for example, who owns the model) are unvalidated.
- **What would make a customer reject it?**
  - A stale CSV model.
  - Blast-radius false alarms.
  - "Illustrative" compliance mappings.
  - No references, and dependence on a single maintainer.
  - AI providers outside their jurisdiction.
  - A crown-jewels map held in a new tool.
- **Issues found during this review and corrected:**
  - Misleading sample cascades.
  - The Exposure page claimed "ranked by what they could take down" while sorting by risk score; it now offers both orders and says so.
  - The stale "Development alpha" report text.
  - Mobile overflow.
  - Map accessibility names.
  - Duplicated calls to action.

## 12. Next steps for real-world validation

1. Recruit 5 participants: 3 resilience or security architects at DORA or NIS2 entities and 2 consultants who run exercises. Give each a moderated 60-minute session on their own (sanitized) inventory export.
2. Tasks and success measures:
   - Import inventory and dependencies (completion; time; errors per row).
   - Find the vulnerability whose patching would disrupt the most critical services (correct answer; time).
   - Run an incident on that asset and export the report (completion).
   - Would you hand this report to a supervisor or client? (yes/no, with reasons)
3. Test the riskiest assumptions explicitly:
   - Will they maintain a dependency model?
   - Is model-driven rehearsal worth more to them than a scenario library?
   - Is the report credible evidence?
4. Instrument privacy-preserving, self-hosted product analytics (an opt-in, aggregate event count per step) so time to first value and step drop-off can be measured in pilots.
5. Decide on the removal candidates after sessions, based on whether any participant uses or asks for them.

## Sources (accessed 2026-11-27; publication date given where shown)

- DORA, Regulation (EU) 2022/2554: https://eur-lex.europa.eu/eli/reg/2022/2554/oj/eng
- NIS2, Directive (EU) 2022/2555: https://eur-lex.europa.eu/eli/dir/2022/2555/oj/eng
- ECB cyber resilience stress test (2024-07-26): https://www.bankingsupervision.europa.eu/press/pr/date/2024/html/ssm.pr240726~06d5776a02.en.html
- KPMG on the 2024 ECB stress test: https://kpmg.com/xx/en/our-insights/ai-and-technology/lessons-learnt-from-the-2024-ecb-cyber-stress-test-and-the-outlook-for-dora.html
- FCA operational resilience: https://www.fca.org.uk/firms/operational-resilience/insights-observations
- NYDFS 23 NYCRR 500.16: https://www.law.cornell.edu/regulations/new-york/23-NYCRR-500.16
- CISA Tabletop Exercise Packages: https://www.cisa.gov/resources-tools/services/cisa-tabletop-exercise-packages
- NCSC Exercise in a Box: https://www.ncsc.gov.uk/section/exercise-in-a-box/overview
- Immersive Crisis Simulator: https://immersivelabs.com/platform/cyber-crisis-simulator
- Hack The Box tabletop exercises: https://www.hackthebox.com/business/tabletop-exercises
- TryHackMe tabletop exercises: https://tryhackme.com/business/solutions/tabletop-exercises ; blog (2026-06-19): https://tryhackme.com/resources/blog/tabletop-templates-are-not-the-answer-for-small-security-teams
- Conducttr pricing: https://www.conducttr.com/pricing
- Cytactic simulation engine (2026-03-23): https://www.prnewswire.com/il/news-releases/cytactic-replaces-traditional-tabletop-exercises-with-in-platform-simulation-engine-302721964.html
- Cyberbit acquires RangeForce (2025-09-23): https://www.businesswire.com/news/home/20250923133716/en/
- SimSpace interview: https://www.techrepublic.com/fr/article/simspace-ceo-it-cybersecurity-training/
- Tenable attack path documentation: https://docs.tenable.com/exposure-management/Content/attack-path/attack-path.htm
- XM Cyber: https://xmcyber.com/product/
- runZero pricing: https://www.runzero.com/pricing
- Wiz toxic combinations (2025-01-24): https://wiz.io/blog/the-anatomy-of-a-toxic-combination-of-risk
- OpenAEV: https://filigran.io/platforms/openaev
- INJECT: https://inject.muni.cz
- Fusion Risk Management operational resilience: https://www.fusionrm.com/solutions/operational-resilience/
- ServiceNow Service Mapping: https://www.servicenow.com/docs/r/it-operations-management/service-mapping/c_UndestandMaps.html
- CSO Online, tabletop mistakes (2026-06-02): https://www.csoonline.com/article/4179644/7-tabletop-exercise-mistakes-that-sabotage-incident-response.html
- Coalfire, reality gap in tabletops (2025-12-02): https://coalfire.com/the-coalfire-blog/the-reality-gap-in-incident-response-tabletops
