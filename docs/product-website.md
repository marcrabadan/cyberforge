# Product website

The static site and the installed console share the same training pages. Open **Exercises → Browser-only training** in the console, or use the standalone site without an account. Assessment and guided practice use fictional cases with tab-local progress. The screenshots illustrate the demo.

## Interactive Labs

Open **Launch interactive labs** from the homepage or **Exercises → Interactive Labs** in the installed app. Five self-contained examples use synthetic data. Pick a role and difficulty or open a case directly. Choose a command or type its exact text. The terminal normalizes whitespace and respects case. Enter `help` for the current list. It never runs a shell or contacts infrastructure.

| Fragment | Scenario | Supported simulated reads |
|---|---|---|
| `labs.html#account` | Windows sign-in | `events 4625 4740`, `inspect ws-025`, `tasks ws-025`, `history jsmith` |
| `labs.html#patch` | Fictional ShopWeb advisory | `show advisory`, `show versions`, `check capacity` |
| `labs.html#network` | VLAN, router, DNS and firewall | `show vlan`, `ip neigh`, `ip route`, `dig orders.example`, `iptables -S`, `check path` |
| `labs.html#friday` | Deployment regression | `kubectl get pods`, `show releases`, `show trace`, `show sql`, `show pool`, `show ledger` |
| `labs.html#crisis` | Nine continuity decisions | `show continuity`, `show services`, `show risks` |

Readings are free. Changes advance the simulated clock by a minute or to the next crisis event. Friday estimates sales impact from the pre-change error rate and €1,000 per degraded minute. These numbers illustrate a scenario. They are not measurements. Recovery verification earns 50 points, distinct reads earn up to 30 and changes earn up to 20 after deductions. Ending early records an incomplete run. Reports include notes and can be downloaded as JSON or printed using the browser’s PDF option. Scores compare the last attempt per scenario while the page remains open.

The local viewer at `labs.html#reader` searches anonymized UTF-8 .log or .txt files up to 256 KiB. It shows the first 200 matches. Common sensitive lines are hidden, but masking is incomplete. Remove secrets before selecting a file. The viewer does not attach files to reports or send them to a server. Select **Clear log** to discard the file. Saved console evidence follows the project retention policy.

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

The source requires the target. Optional columns are `relation_type` and then `group`. The drill models mandatory depends_on, attached_to and runs_on edges. It reports skipped connects_to and hosts rows and rejects dependency groups, cycles, duplicate edges and invalid rows. Use UTF-8 up to 64 KiB, 50 modeled assets and 200 rows. Choose a service to see its prerequisites. Only the selected dependency chain participates. All failures and checks are simulated.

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
A repository administrator must select **Settings → Pages → Build and deployment → Source → GitHub Actions**. The repository is currently private; verify Pages eligibility and intended site visibility before deploying. Do not change repository visibility merely to deploy without an explicit decision. Private GitHub links require authorization. Merge this PR to main after reviewing the site; run Product website workflow manually if necessary. Only main can deploy. The expected project URL is https://marcrabadan.github.io/cyberforge/ if enabled.

The workflow generates three illustrative demo screenshots and an Open Graph PNG, checks basic browser rendering on desktop and mobile, and uploads only the generated static site. Review the workflow results and published URL before sharing externally. The MP4 teaser remains a separate promotional asset.
