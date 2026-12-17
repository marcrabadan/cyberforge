# P3 · Website, imports and privacy

**Proposed owners** · Frontend, privacy and accessibility teams. The web demo runs independently. Connecting it to persistent exercises requires [P0](P0-estado.md) and [P2](P2-formacion.md). This phase covers sections 18, 19, 22 and 26.

## Limits users should know

| Available workflow | Remaining work |
|---|---|
| Interactive Labs · Five role-based cases, a simulated read-only terminal, predefined changes, verification, a brief comparison, JSON export and printing. The terminal does not provide shell access. | Add variants of each case at all four levels, progressive hints and decision comparisons. Manually check charts and PDFs for accessibility. |
| Infrastructure · Combine failures and add a replica in the sample order system. | Support visual editing of any imported topology and preview configuration changes while preserving the original. |
| Survive the Chaos · Process a CSV of required dependencies locally. Limits are 50 assets, 200 rows and 64 KiB. | Identify unknown relationships, redundancy groups and cycles. Support safe edits and generate patching and vulnerability exercises from inventory. |
| Local viewer · Search UTF-8 .log and .txt files up to 256 KiB for literal text and see the first 200 matches. | Add CSV, JSON, JSONL, structured Syslog, EVTX and observability exports. Normalize time zones, flag events, detect duplicates and build a case from selected entries. |

## Remaining work and acceptance criteria

1. Add local previews for JSON, YAML, Terraform plans, Kubernetes manifests, Helm values, Compose, Ansible inventories, CMDB data and diagrams. Reuse the applicable metadata rules from `cyberforge/iac.py` and keep the file on the device. Ask users to clarify ambiguous relationships and keep their status unknown until resolved.
2. Improve redaction of multiline secrets, encoded values and personal identifiers. The current filter hides lines containing common markers and can miss sensitive data. Use only anonymized samples. Keep content out of URLs, telemetry, storage, third-party reports and AI systems.
3. Extend tests to cover empty, invalid and oversized files and text that resembles HTML. Interrupt a read, clear the contents, reload and navigate back. Inspect network traffic, caches, IndexedDB and storage in each supported browser. Verify that an explicitly downloaded report excludes the local file.
4. Check public Pages links after an authorized deployment. Navigate the home page, all five cases and the viewer using a keyboard, screen reader, zoom and touchscreens. Test Chrome, Firefox and Safari. Attach observations and measured response times.

The local processing guarantee applies to the viewer and CSV simulator. The console saves projects and their evidence. The earlier guided practice and knowledge test use separate session storage.
