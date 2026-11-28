# Getting started

Requires Python 3.12+.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export CYBERFORGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn cyberforge.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and authenticate with the token. Create a project, import examples/assets.csv and examples/relationships.csv, import fictional examples/advisories.json, create a snapshot and simulate a failure. API documentation: /docs.

Run tests with `python -m unittest discover -s tests -v`.

[Home](Home.md)
