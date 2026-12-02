# ADR-0012: TypeScript SPA for new workflows (strangler)

**Status:** Proposed. Requires decision D-04. · **Date:** 2026-12-02

## Context
The console is ~2,000 lines of untyped vanilla JS with global mutable state (`static/app.js:3`). The audit reproduced a mixed-revision rendering defect caused by joining results with current state. The target UI is mostly new: change-set editor, diffs, zone matrices, path views, timelines, and topology at 2,000 nodes.

## Decision
New workflows are built in a TypeScript SPA (React + Vite; Cytoscape.js for topology; client generated from OpenAPI v2). It is served by the same FastAPI app under `/app`, with the same CSP. The legacy console is frozen and retired by stage S4.

## Alternatives
- *Continue vanilla JS:* lowest immediate cost, but no type safety against the envelope contract, and no component testing ecosystem for complex views.
- *Server-rendered (HTMX):* good for forms, weak for graph/diff interactivity.

## Consequences
+ Typed contract adherence; component and E2E tests. − Build toolchain added (Node in CI only; output is static assets). − Two UIs during transition.
