# Getting started

Requires Python 3.12+.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn cyberforge.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and authenticate with the token.

- **Quickest start:** on **Home**, choose one of the [example environments](Example-Environments.md) and select **Load into a new project**. Its exercises are listed next to the picker.
- **Your own model:** create a project, then in **Infrastructure** import `examples/assets.csv` and `examples/relationships.csv` (or your own CSV, IaC or SBOM files; see [Infrastructure inventory](Infrastructure-Inventory.md)). Add `examples/advisories.json` (two real CVEs) in **Exposure**.

Then simulate a failure in **Impact** and review candidates in **Exposure**. API documentation: /docs.

Run tests with `python -m unittest discover -s tests -v`.

[Home](Home.md)
