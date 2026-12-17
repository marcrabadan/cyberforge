# P2 · Role-based practice and assessment

**Proposed owners** · Training, domain specialists and product teams. This phase depends on [P0](P0-estado.md) and the relevant operations in [P1](P1-operaciones.md). It covers sections 3, 4, 16, 17 and 21.

## Scenario catalog to complete

Five examples are playable on the website. Each of the following 35 titles needs a new exercise or confirmation that an existing exercise meets the requirements. For titles such as Zero Trust Migration and Sovereign Shield, compare the objectives, decisions, consequences and tests before creating another scenario.

- **Junior** · The Broken DNS, Disk Full, The Missing Route, Service Down, The Expired Certificate, Wrong Permissions, The Forgotten Update, The Silent Printer, The Unknown Error.
- **Mid** · The Firewall Mistake, The Memory Leak, The Failed Backup, The Slow Database, The Broken VPN, The Failed Deployment, The Missing Logs, The Oracle Listener.
- **Senior** · The Connection Storm, The Oracle Outage, The Kubernetes Collapse, The Silent Failure, The Broken Upgrade, The Replication Crisis, The Message Backlog, The Lost Quorum, The Vulnerable Dependency.
- **Architect** · The Invisible Incident, The Datacenter Blackout, Zero Trust Migration, The Broken Supply Chain, The Global Outage, The Disaster Recovery Test, The Human Factor, Sovereign Shield, The Impossible Deadline.

## Remaining work

1. Complete all twenty roles, from support staff to CISO, with specific permissions, responsibilities and evidence requirements. The lab selector currently filters the five scenarios by assigned role. The separate assessment covers networking, infrastructure and SOC operations at four levels.
2. Version each difficulty variant. Start with a guided incident involving 3–5 assets. Progress to 10–20 assets with partial information, 30–100 with concurrent incidents and more than 100 with business constraints. These design targets still need validation.
3. Provide distinct modes for learning, practice, experimentation, investigation, diagnosis, challenges, crisis response, exams, architecture reviews, disaster recovery, teamwork and exercises using participants’ own infrastructure or logs. Withhold hints and solutions until assessment submission. Retain evidence for each participant’s attempt.
4. Version the scoring rubric for each role. Initially award 15 points for diagnosis, 10 for log analysis, 10 for correlation, 15 for root cause identification, 10 for security, 10 for resolution, 10 for availability and 5 each for risk, efficiency, communication and documentation. The website currently uses a shorter 30/20/50 rubric and compares attempts with the previous run while the page remains open.
5. Use timestamped events to calculate MTTD, MTTA, MTTR, SLA compliance, RTO, RPO, exposure, cost and residual risk. Explain unknown values and how hints, induced incidents and unnecessary changes affect the results. Include progress by competency, recommendations, alternatives and verifiable evidence in JSON and PDF reports.

## Acceptance test

Have two instructors grade the same attempts using a published rubric. Compare a safe approach, an alternative solution, an abandoned attempt and a recovery that compromised data integrity. Verify results by participant and session, export them, reopen them and compare. An abandoned attempt must never receive a passing grade. Verify that operators cannot access another tenant’s answers. Publish the instructors’ review of each variant.
