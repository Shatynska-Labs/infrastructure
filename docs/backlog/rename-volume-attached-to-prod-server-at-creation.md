---
kind: change
waits_on: [rename-the-requirements-that-read-narrower-than-they-are]
design_with: [sweep-the-stale-scenario-titles-and-check-them]
recorded_by: rename-the-requirements-that-read-narrower-than-they-are
re_checked: 2026-11-30
---

*Volume Attached to Prod Server at Creation* (`openspec/specs/iac-data-volumes/spec.md`) names production, but its text also governs `main-staging`'s volume, which is coupled to its server. *Conditional Volume Creation* cites it by that name. It has the same defect as the four names `rename-the-requirements-that-read-narrower-than-they-are` retired, and it is renamed the same way: `REMOVED` + `ADDED`, so that the retired-names sweep learns the old name, followed by a sweep of its citations.

- **Kind**: It owes a `REMOVED`/`ADDED` delta in `iac-data-volumes` and a citation sweep.
- **Recorded by**: `rename-the-requirements-that-read-narrower-than-they-are`. The operator scoped that change's renames to the backlog entry's list, and this requirement was not on it.
