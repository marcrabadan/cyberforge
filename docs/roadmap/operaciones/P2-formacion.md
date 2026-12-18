# P2 · Role-based practice and assessment

**Proposed owners** · Training, domain specialists and product teams. This phase depends on [P0](P0-estado.md) and the relevant operations in [P1](P1-operaciones.md). It covers sections 3, 4, 16, 17 and 21.

## Saved case studies

Open **Exercises → Operator case studies** with a project editor account. Each row of `cyberforge/catalog/operations.psv` is an independent tabletop fixture. The 35 cases below have a primary observation, a cross-check, competing diagnoses, two viable responses, an unsafe action, a refused authority violation, consequences and a verification criterion. These short assessments are separate from existing long-form missions with similar names.

Choose practice or exam. Explain five decisions. The server stores the synthetic case, shuffled choices, role, rubric weights, inventory revision, participant and journal together. Use **Resume or review** after sign-in. An inventory revision change blocks further grading of that attempt. You may still abandon it. The limit is 256 attempts per project. Responses and notes are stored in the project database and included in that participant's JSON report. Use synthetic explanations. A printed report includes decisions for completed attempts. The practice coach suggests a case for the most frequently missed competency.

### Rubric operator-v1

Each role has an evidence requirement and a simulated mandate to apply, escalate or authorize. This never grants real project permissions. Practice allows three recorded hints. Exams refuse hints on the server. Submitted attempts reveal the reference response and alternative. Active and abandoned attempts have no grade. The exercise is self-assessment. Anyone with source access or previous submissions can study the case beforehand.

| Dimension | Points | Test |
|---|---:|---|
| Diagnosis | 15 | Correct cause |
| Logs | 10 | Role-appropriate evidence |
| Correlation and root cause | 10 + 15 | Both evidence and cause correct |
| Security | 10 | Safe primary or alternate change |
| Resolution | 10 | Safe change and specific proof |
| Availability | 10 | Resolution within the 12-minute exercise budget |
| Risk | 5 | Safe change and qualified handover |
| Efficiency | 5 | Safe, within budget and unassisted |
| Communication | 5 | Qualified handover |
| Documentation | 5 | A rationale for every decision. Text quality requires human review. |

Passing requires at least 80 points, correct evidence and cause, a safe change, verification and a qualified handover. A role violation or an unqualified all-clear blocks a pass regardless of points. Each decision costs two simulated minutes. The alternative response takes five instead of two. Each hint costs one and removes efficiency credit. Verification time is taken from the verification decision even if help is requested later. The exercise budget includes handover. Incident start, service denominator and recovery-point timestamps are unknown in these cases.

### Catalog

- **Junior** · The Broken DNS, Disk Full, The Missing Route, Service Down, The Expired Certificate, Wrong Permissions, The Forgotten Update, The Silent Printer, The Unknown Error.
- **Mid** · The Firewall Mistake, The Memory Leak, The Failed Backup, The Slow Database, The Broken VPN, The Failed Deployment, The Missing Logs, The Oracle Listener.
- **Senior** · The Connection Storm, The Oracle Outage, The Kubernetes Collapse, The Silent Failure, The Broken Upgrade, The Replication Crisis, The Message Backlog, The Lost Quorum, The Vulnerable Dependency.
- **Architect** · The Invisible Incident, The Datacenter Blackout, Zero Trust Migration, The Broken Supply Chain, The Global Outage, The Disaster Recovery Test, The Human Factor, Sovereign Shield, The Impossible Deadline.

## Estate variants and team incidents

The optional `estate-v1` rehearsal uses the same five graded steps and a pinned dependency forecast. **Junior** has four assets and a mandatory worker. **Mid** has 16 and a redundant pair. **Senior** has 48 with one worker already down. **Architect** has 128 with a concurrent outage and an approval constraint. The latter two apply a peer outage to a project only when a group member exists. Compare the projected outage with the individual and grouped failures in Impact. Synthetic counts are scenario inputs, not load results.

For teamwork, open **Exercises → Incident command**, enable **Collaborative exercise**, start an incident and assign another project member by subject. The facilitator can assign commander, analyst, containment, recovery or observer. Enter a rationale before acting. Participants see the actor, role at decision time, rationale and outcome in the timeline and report. Team scores remain separate from personal practice. Removing a member revokes access to that incident. Never enter private credentials. Verify with `python -m unittest discover -s tests -p test_p4_p5.py`.

## Remaining work

1. The console has twenty role profiles with a shared scoring algorithm. Extend the authority model to independent role-specific actions. The separate assessment covers networking, infrastructure and SOC operations at four levels.
2. Validate the four estate sizes with instructors and extend variable estate sizes beyond patch rehearsals.
3. Provide distinct modes for learning, practice, experimentation, investigation, diagnosis, challenges, crisis response, exams, architecture reviews, disaster recovery, teamwork and exercises using participants’ own infrastructure or logs. Withhold hints and solutions until assessment submission. Retain evidence for each participant’s attempt.
4. Calibrate role-specific variants with instructors. The website currently uses a shorter 30/20/50 rubric and compares attempts with the previous run while the page remains open.
5. Use timestamped events to calculate MTTD, MTTA, MTTR, SLA compliance, RTO, RPO, exposure, cost and residual risk. Explain unknown values and how hints, induced incidents and unnecessary changes affect the results. Include progress by competency, recommendations, alternatives and verifiable evidence in JSON and PDF reports.

## Acceptance test

Have two instructors grade the same attempts using a published rubric. Compare a safe approach, an alternative solution, an abandoned attempt and a recovery that compromised data integrity. Verify results by participant and session, export them, reopen them and compare. An abandoned attempt must never receive a passing grade. Verify that operators cannot access another tenant’s answers. Publish the instructors’ review of each variant.
