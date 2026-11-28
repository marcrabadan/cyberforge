# Product website

This static English-language site is independent of the FastAPI application. The demo uses fictional data and no backend, tokens or Kubernetes workloads. Screenshots are generated from the concept demo, not from the application.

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
