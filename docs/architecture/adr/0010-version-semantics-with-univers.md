# ADR-0010: Ecosystem-aware version semantics with `univers`

**Status:** Accepted (2026-12-02) · **Date:** 2026-12-02

## Context
`core.findings` compares versions as literal strings. Ranges such as `<2.0` are accepted but never match (audit A8), and the advisory schema lacks an ecosystem discriminator. Fleet patching (UC-05) depends on correct deb/rpm/semver comparison.

## Decision
Use **`univers`** (Apache 2.0, AboutCode) for version parsing and VERS range evaluation across ecosystems (deb, rpm, semver/npm, pypi, maven, nuget, gem, golang, and more). Advisories store ranges as VERS strings with an explicit ecosystem. Unsupported syntax is rejected at import. Matching keeps all observations with provenance, and precedence prefers the most specific evidence.

## Alternatives
Own comparators (error-prone, especially dpkg epochs and rpm rules); `packaging` (PEP 440 only); OSV-only matching (only for public coordinates; private software still needs local ranges).

## Consequences
+ Correct matching across ecosystems; VEX-friendly. − New dependency (pinned and audited).
