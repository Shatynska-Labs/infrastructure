---
kind: change
waits_on: []
design_with: []
recorded_by: "the 2026-09-15 work that gated the window's own pull request with a draft"
re_checked: 2026-12-02
---

`platform/README.md`'s *Upgrading the PostgreSQL major version* asks the operator to hold every other `platform/**` merge and every `platform-deploy.yml` dispatch for the length of the window. Nothing enforces it, and the failure is silent: step 2 leaves the host without the `postgres` container its Compose definition declares, so any platform deploy landing in the gap (an unrelated merge, or the rebuild dispatch in `docs/runbook-rebuild.md`) recreates it on the **old** major with an empty cluster, undoing step 2 without an error. The window's own pull request is already gated (opened as a draft, marked ready only once the store is cleared); a draft gates only itself.

The class is wider than PostgreSQL: the platform stack is deployed wholesale on every merge, so any window that leaves the host deliberately out of step with the committed definition can be undone by a deploy. `platform-deploy.yml`'s per-stack `concurrency` group serialises deploys but does not refuse one. A refusal needs state that outlives a run (a repository variable, an issue label, a file on the host, an Environment gate); the design must cover a window abandoned half-way and say what a held merge does: queue and land unwatched at release, or fail loudly and be re-run.

- **Kind**: It needs operator decisions: where the lock lives, who releases it, and whether a held deploy queues or fails.
- **Reboot windows**: since `notice-a-pending-reboot-and-decide-what-does-it`, production never reboots itself; it is rebooted by hand under `docs/runbook-reboot.md`, which tells the operator not to reboot during a deploy. Staging reboots itself at 03:00 UTC when a reboot is pending (`ansible/inventory/group_vars/staging.yml`), a scheduled outage that nothing keeps a staging deploy out of.
- **Recorded by**: the 2026-09-15 work that gated the window's own pull request with a draft (change name not recorded); that half was a fix, this half needs a mechanism and decisions.
