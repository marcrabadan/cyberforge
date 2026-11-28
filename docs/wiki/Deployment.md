# Deployment

## Local application

Follow [Getting started](Getting-Started.md). SQLite is the default. For PostgreSQL use CYBERFORGE_DATABASE_URL; back up data and follow migration instructions in the repository README.

## OrbStack

Select the intended context, install Helm and Docker, set CYBERFORGE_TOKEN and run `./scripts/run.sh`. Use the printed port-forward. `./scripts/down.sh` removes the release but retains the PVC. Controller mode requires a separate lab namespace and a pre-existing database secret.

Run `python scripts/smoke.py --require-kubernetes` with an editor or admin token to exercise the live lab workflow. Independently validate CNI enforcement.

## GitHub Pages

The product site is static, separate from the API. In Settings → Pages select GitHub Actions as Source. Run the Product website workflow from main, inspect build and deployment jobs, and verify the site and demo. Generated screenshots are illustrative. GitHub Pages cannot host the FastAPI application.

[Home](Home.md)
