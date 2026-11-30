---
kind: change
waits_on: [size-platform-container-resource-limits]
design_with: []
workstream: none
recorded_by: size-platform-container-resource-limits
re_checked: 2026-11-30
---

Only `basis-api` among the application containers on production declares a memory limit (512 MiB, in its own repository); `portfolio-web`, `shatynskyj-web` and `dro-psypra-web` declare none, and `portfolio-web`'s working set peaked at 494 MiB over the 28 days to 2026-11-30. Once the platform's own services are bounded, an unbounded application is what can still take the host's memory. `docs/onboard-an-application.md` says nothing about a limit, so a new application gets none by default. The fix is a stated expectation in that runbook, sized the way `size-platform-container-resource-limits`'s `design.md` sizes the platform's services, plus a limit in each existing application's own repository. The near-limit alert that change adds already covers any application that sets one.

- **Kind**: It needs the operator's decision on whether a limit is required of every application or recommended, and it touches other repositories.
- **Recorded by**: Application containers' limits belong to each application's own repository and the onboarding runbook, outside the platform stack this change bounds.
