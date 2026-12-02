# ADR-0012: TypeScript SPA for new workflows (strangler)

**Status:** Proposed · **Date:** 2026-12-02 · **Owner:** Frontend + Product · **Requires:** D-04

## Context
The console is ~2,000 lines of untyped vanilla JavaScript with global mutable state (`static/app.js:3`). A mixed-revision rendering defect came from joining results with current state (audit A12). The target UI is mostly new: Workbench canvas, change editor, diffs, timelines, policy and path views, and topology up to 2,000 nodes.

## Problem statement
Which frontend approach can render complex, revision-bound views reliably and testably without a big-bang rewrite?

## Decision
New workflows in a TypeScript SPA: React + Vite, Cytoscape.js for graphs, and a client generated from the OpenAPI v2 contract. Served by the same FastAPI app under `/app` with the same CSP. The legacy console is frozen and retired by migration stage S4.

## Alternatives considered
Continue vanilla JS (lowest immediate cost, no type safety on the envelope contract); server-rendered HTMX (good for forms, weak for graph and diff interactivity); Svelte/Vue (viable; React chosen for ecosystem and hiring breadth, not technical necessity).

## Technical justification
A generated typed client enforces the envelope contract at compile time. Cytoscape.js (MIT) is a mature graph library with layout extensions suited to topology rendering.

## Consequences
+ Typed contracts, component and E2E testing.
− Node toolchain in CI; two UIs during transition.

## Dependencies
ADR-0003 (envelope), OpenAPI v2 (Increment 1).

## Risks
Scope creep in UI work; topology rendering performance at 2,000 nodes (AC-2.20, unmeasured).

## Limitations
No offline-first or mobile-specific UI.

## Verification criteria
AC-0.5, AC-1.23, AC-1.30, AC-1.39, AC-1.42, AC-2.20.

## Reconsideration triggers
Measured rendering limits; a team skills mismatch; D-04 rejected.
