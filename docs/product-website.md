# Product website

The static site and the installed console share the same training pages. Open **Exercises → Browser-only training** in the console, or use the standalone site without an account. Assessment and guided practice use fictional cases with tab-local progress. The screenshots illustrate the demo.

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
