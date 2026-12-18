# Product website

The static site and the installed console share the same training pages. Open **Exercises → Browser-only training** in the console, or use the standalone site without an account. Assessment and guided practice use fictional cases with tab-local progress. The screenshots illustrate the demo.

## Interactive Labs

Open **Launch interactive labs** from the homepage or **Exercises → Interactive Labs** in the installed app. Thirteen self-contained examples use synthetic data. Filter by role and original difficulty. **Play at** changes the challenge independently. Junior offers guided practice, Mid requires every diagnostic source, Senior adds telemetry loss and an independent final reading, and Architect adds a verified handover. The higher patch levels introduce a compatibility check. Choose a command or type its exact text. The terminal normalizes whitespace and respects case. Enter `help` for the current list. It never runs a shell or contacts infrastructure.

| Fragment | Scenario | Supported simulated reads |
|---|---|---|
| `labs.html#account` | Windows sign-in | `events 4625 4740`, `inspect ws-025`, `tasks ws-025`, `history jsmith` |
| `labs.html#patch` | Fictional ShopWeb advisory | `show sbom`, `show exposure`, `show advisory`, `show versions`, `check capacity` |
| `labs.html#network` | VLAN, router, DNS and firewall | `show vlan`, `show interfaces`, `show return route`, `ip neigh`, `ip route`, `dig orders.example`, `iptables -S`, `check path` |
| `labs.html#friday` | Deployment regression | `kubectl get pods`, `show releases`, `show trace`, `show sql`, `show pool`, `show ledger` |
| `labs.html#crisis` | Nine continuity decisions | `show continuity`, `show services`, `show risks` |
| `labs.html#linux` | Inode exhaustion | `journalctl -u writer`, `df -i`, `systemctl status writer`, `show requests` |
| `labs.html#oracle` | Billing outage | `lsnrctl status`, `show processes`, `show account`, `show ledger` |
| `labs.html#edge` | Branch isolation | `show dhcp`, `show ntp`, `dig +dnssec`, `show certificate`, `nft list ruleset` |
| `labs.html#cluster` | Kubernetes collapse | `show rollout`, `kubectl get pods`, `show limits`, `show pvc`, `show voters`, `show receipts` |
| `labs.html#continuity` | Two-site recovery | `show ledger`, `show writers`, `show capacity`, `show impact` |
| `labs.html#campus` | Dual-stack VPN | `show interfaces trunk`, `show spanning-tree`, `show lacp`, `ip -6 neigh`, `show aaa`, `show ipv6 route`, `show translations`, `show tunnel`, `show queues`, `show proxy`, `check dual stack` |
| `labs.html#hybrid` | Cross-cloud zone loss | `show zones`, `show identity`, `show storage`, `show trace H17`, `show budget` |
| `labs.html#maintenance` | Layered upgrade | `show manifest`, `show compatibility`, `show inventory`, `show availability` |

Readings are free. Changes advance the simulated clock by their modeled cost. The layered upgrade closes after 40 simulated minutes. Friday estimates sales impact from the pre-change error rate and €1,000 per degraded minute. These numbers illustrate a scenario. They are not measurements. Recovery verification earns 50 points, distinct reads earn up to 30 and changes earn up to 20 after deductions. Ending early records an incomplete run. Reports include notes and can be downloaded as JSON or printed using the browser’s PDF option. Compare the first changed decision, score and recovery results with the last attempt per scenario and variant while the page remains open. Browser hints carry no penalty. Saved operator case studies use a [separate assessment rubric](roadmap/operaciones/P2-formacion.md).

The local viewer at `labs.html#reader` accepts text up to 256 KiB and 5,000 lines or records. Use UTF-8 text (.log, .txt), simple CSV with the header `timestamp,source,message`, a JSON object or array, or one JSON object per line (.jsonl). The message must be a string. Text may start with a timestamp and source, optionally preceded by a syslog priority and version 1. Use ISO timestamps with Z or an explicit offset. UTC ranges include the start and exclude the end and unknown timestamps. Exact repeated inputs are flagged. The viewer shows up to 200 matches and 50 groups. Flag original line IDs to build a timeline. Add a hypothesis and a check that could disprove it. **Review investigation** highlights duplicate delivery, unknown timestamps and the need for independent evidence. It does not grade the diagnosis. See the [event and filter guide](roadmap/operaciones/event-reference.md). Common sensitive lines are hidden, but masking is incomplete. Remove secrets before selecting a file. The viewer does not attach files to reports or send them to a server. Select **Clear log** to discard the file. Saved console evidence follows the project retention policy.

For Windows JSON use numeric `Id`, ISO `TimeCreated`, `ProviderName` and `Message`. Binary EVTX 3.x is limited to 8 MiB, 5,000 records and complete chunks. The viewer reads record numbers and UTC write times only. It checks container structure and record lengths. It does not check CRCs, recover damaged chunks or decode BinXML. A record number is never treated as an event ID. See the [EVTX layout](https://github.com/libyal/libevtx/blob/main/documentation/Windows%20XML%20Event%20Log%20%28EVTX%29.asciidoc).

Run `node scripts/test_operations.js` for deterministic scenarios and the site build below for Chromium journeys. See the [coverage matrix and pending phases](roadmap/operaciones/README.md).

## Interactive infrastructure

In **Infrastructure**, tap a node to inject or clear a fault. Restore the database, fail the firewall and follow the blocked services. Enable a replica and fail one or both databases. The optional office connection never propagates an outage. **Restore all** clears faults and keeps the selected replica configuration.

**Try your own CSV** opens a fresh, memory-only drill. Import the file, select a service and use the dependency map for untimed fault injection. Changing the service or level clears these faults. Starting the timed drill resets the service to its baseline before applying the first wave.

## Survive the chaos

Serve the site with `python -m http.server 8080 --bind 127.0.0.1 --directory website` and open http://127.0.0.1:8080/chaos.html. Choose **Use example** or import an anonymized CSV such as [the app template](../cyberforge/static/samples/relationships.csv).

```csv
source_id,target_id
portal,api
api,db
db,volume
```

The source requires the target. Optional columns are `relation_type` and then `group`. The drill models mandatory depends_on, attached_to and runs_on edges. It reports skipped connects_to and hosts rows and rejects cycles, duplicate edges and invalid rows. For each source, one healthy member satisfies each named group. A surviving member means reduced redundancy. Use **Edit dependencies in a working copy** to change the group and **Reset original** to undo all edits. Use UTF-8 up to 64 KiB, 50 modeled assets and 200 rows. Choose a service to see its prerequisites. Only the selected dependency chain participates. All failures and checks are simulated.

The JSON preview recognizes Compose services with explicit depends_on, simple Terraform managed addresses with root-module depends_on, Kubernetes objects or Lists including rendered Helm JSON, nested Ansible all.hosts and inventories with asset_id and explicit depends_on relationships. Use short anonymized identifiers. Review the proposed rows before accepting. Only linked nodes enter the drill. Omitted links remain outside the model. Use `.yaml` or `.yml` for simple indented mappings and sequences. Multiple documents must be Kubernetes manifests. The preview proposes a link for a Service whose selector matches exactly one supported workload in the same namespace. Other selectors require review. Helm values are supported only when they explicitly declare a services mapping like the example below. No template is evaluated. Anchors, aliases, tags, duplicate keys, tabs, complex flow values and multiline strings are unsupported.

```yaml
services:
  storefront:
    depends_on: [api]
  api:
    depends_on: [db]
  db: {}
```

For Mermaid `.mmd` imports use an unlabelled `flowchart LR` header and one line per dependency such as `storefront --> api`. The source requires the destination. Check this convention against the original diagram. Scripts, directives, styling and nested diagrams are unsupported. The parser reads identifiers without rendering the diagram.

Open **Rehearse a security patch on this map**, select a pilot, check runtime and compare the restart forecast with the active dependencies. Test a backup, install, restart and verify. Roll back to see exposure reopen. This overlays fictional versions on the selected node. It never inspects actual software. Changing selection, resetting the map or entering the timed drill starts separate practice.

The chaos page reads the file into memory, disables network connections via Content Security Policy and clears the model when you leave or choose **Clear data**. It has no project or storage integration. Use anonymized identifiers and omit secrets. Ordinary web page requests can still appear in host logs. Regular console imports persist in the project database.

## Preview locally
```sh
python -m pip install playwright==1.51.0
python -m playwright install chromium
python scripts/build_product_site.py
python -m http.server 8080 --directory _site
```
Open http://localhost:8080.

## Enable GitHub Pages
The [Vargr Labs website](https://vargr-labs.pages.dev/) runs on Cloudflare Pages. [GitHub Pages](https://marcrabadan.github.io/cyberforge/) is the fallback. Only main deploys. See [launch instructions](launch.md) for promotion, opt-in progress and measurement.

The workflow generates three illustrative demo screenshots and an Open Graph PNG, checks basic browser rendering on desktop and mobile, and uploads only the generated static site. Review the workflow results and published URL before sharing externally. The MP4 teaser remains a separate promotional asset.

## Vargr Labs publishing

The build applies public branding to the generated copies. The installed CyberForge console and source repository keep their names. Browser storage is origin-specific. History from the GitHub site stays there. Use synthetic data on both sites.

The existing Cloudflare Direct Upload project is `vargr-labs`, production branch `main`. In GitHub Settings → Secrets and variables → Actions, set repository secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. Use a dedicated API token limited to Cloudflare Pages Edit for the target account. Never copy a personal OAuth session into CI. Rerun Product website on main using workflow_dispatch. Pull requests never publish. Without either secret the Cloudflare step emits a warning and GitHub Pages continues independently.

Check the deployment URL, /labs#patch, /robots.txt and /sitemap.xml. Verify CSP and a 404 for an unknown path. For rollback, select the last good production deployment in Cloudflare Pages and revert the offending source change before the next release. Rebuild the campaign from the same commit using scripts/launch_media.py.
