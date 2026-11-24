# CyberForge

Cyber defence and resilience training platform. Understand. Simulate. Train.

## Run locally

Python 3.11+; no third-party dependencies.

```sh
python -m cyberforge
python -m unittest discover -s tests -v
```

Open http://127.0.0.1:8080. This single-user prototype binds to loopback only.

## First vertical slice

- Intelligence: import an asset inventory and declared dependencies from CSV.
- Digital Twin: simulate outages and propagate impact across required dependencies.
- Labs: load declarative scenario files, practice containment/recovery, and evaluate outcomes.
- No production connections, scanning, updates or malware execution.

CSV columns: id,name,type,depends_on. Separate dependency IDs with semicolons. See examples/inventory.csv. An edge means the source requires the target; redundancy and capacity are not modeled yet.

## Extending scenarios

Add a JSON file to scenarios/ (JSON is also a YAML 1.2 subset). Each specifies id, title, role, briefing, assets, initial_failures, objectives and evidence. No executable plugin code is accepted. Restart the application to discover new scenarios. See scenarios/patch-storm.json.

## Roadmap

1. Versioned asset snapshots, dependency confidence, evidence provenance and advisory matching.
2. Shared scenario contracts, richer virtual components and deterministic event replay.
3. Isolated on-demand Kubernetes runtime, quota and cleanup; never production credentials.
4. Optional read-only security integrations, patch planning and finding-to-lab conversion.
5. AI assistant with evidence citations and no direct execution privileges.
6. OT/critical infrastructure, safety constraints and team exercises.

This is a simulation prototype, not a production security scanner or calibrated digital twin. No authentication, persistence or multi-user isolation yet. Do not expose it to a network.
