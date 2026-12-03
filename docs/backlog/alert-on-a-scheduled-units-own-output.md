---
kind: change
waits_on: []
design_with: []
recorded_by: report-refused-removals-in-the-host-prune
re_checked: 2026-12-02
---

`prune-host-images` writes its outcome to the journal and nothing reads it. The dead-man's switch covers the unit not running, not what a successful run reported, so a prune that refuses the same image weekly, or whose `considered` count collapses, is green. The sharpest case: a runtime that stops responding mid-loop leaves the prune reporting every remaining candidate refused and still exiting zero, so the heartbeat goes green on a half-done run (signature in `ansible/roles/image_prune/README.md`, which cites this entry).

Mechanism: node-exporter's textfile collector, with rules in the inline `prometheus_rules`. Since `notice-a-pending-reboot-and-decide-what-does-it` the host has a shared directory for host units' metrics, `/var/lib/host-metrics` on the root disk, created by the `host_metrics` role and collected by node-exporter, under *Host Units Write Metrics Into One Shared Directory on the Root Disk* in `openspec/specs/iac-host-configuration/spec.md`. A writer follows that requirement's file contract and runs after `host_metrics` in `host-baseline.yml`, and `TextfileMetricsUnreadable` already covers the directory. `hardening`'s pending-reboot writer is the worked example, including an alert for its own file going missing or stale. Decide whether the prune script writes the textfile (making metrics part of a script governed by *A Run That Cannot Determine the Keep Set Completely Removes Nothing*) or a wrapper does (a second thing that can silently stop). Shape it for every scheduled host unit, not the prune alone.

- **Kind**: It needs the script-or-wrapper decision, spans a role and alert rules, and owes deltas to `iac-host-configuration` and `iac-platform-services`.
- **Recorded by**: `report-refused-removals-in-the-host-prune`, which found `image_prune`'s README already citing this deferral without a record; out of a reporting change's scope.
