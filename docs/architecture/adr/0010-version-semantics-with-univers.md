# ADR-0010: Ecosystem-aware version semantics with `univers`

**Status:** Proposed · **Date:** 2026-12-02 · **Owner:** Architecture + Security

## Context
`core.findings` compares versions as literal strings. Ranges like `<2.0` never match (audit A8), and the advisory schema lacks an ecosystem. Fleet patching and exposure depend on correct deb, rpm and semver comparison.

## Problem statement
How should vulnerability applicability be computed across package ecosystems, with explicit uncertainty?

## Decision
Use `univers` (Apache 2.0, AboutCode) for version parsing and VERS range evaluation. Advisories store ranges as VERS strings with an explicit ecosystem, and unsupported syntax is rejected at import. All observations are kept with provenance, and the most specific evidence decides the status.

## Alternatives considered
In-house comparators (error-prone: dpkg epochs, rpm rules); `packaging` (PEP 440 only); OSV-only matching (public coordinates only).

## Technical justification
VERS is a cross-ecosystem range standard, and `univers` implements the ecosystem-specific comparison rules that are easiest to get wrong.

## Consequences
+ Correct matching across ecosystems; VEX-friendly.
− A new pinned dependency.

## Dependencies
ADR-0008 (exposure via reachability).

## Risks
Library maintenance (pinned and audited by `pip-audit` in CI).

## Limitations
Vendor-specific firmware versioning without an ecosystem needs per-profile comparators.

## Verification criteria
AC-0.4, AC-3.8, AC-3.10.

## Reconsideration triggers
Library abandonment; an ecosystem required that univers does not support.
