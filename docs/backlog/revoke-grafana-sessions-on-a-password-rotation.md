---
kind: change
waits_on: []
design_with: []
workstream: deliver-platform-secrets-intact-and-rotate-them-cleanly
recorded_by: make-a-rotated-secret-reach-the-running-service
re_checked: 2026-11-30
---

A rotated `PLATFORM_GRAFANA_ADMIN_PASSWORD` now becomes the only password Grafana accepts once the deploy finishes, but login sessions opened with the previous one survive it. Measured locally on 2026-11-30 (Grafana 13.3.0 and 13.3.1): a session cookie issued under the old password still answered `/api/user` with `200` after the rotation recreated the container, while the old password got `401`. A session someone opened with a leaked password therefore stays valid until Grafana expires it (defaults: 7 days inactive, 30 days maximum). Today the leak response in `docs/bootstrap-a-new-host.md` Appendix A has the operator force logout of `admin`'s sessions by hand.

Revoking them automatically needs an authenticated call to Grafana after it starts (the admin API's logout of a user's sessions), which the start-time password reset cannot make, and a decision on whether every rotation or only a deliberate one revokes sessions.

- **Kind**: It needs that decision and a place for a post-start step, and owes an `iac-platform-services` delta to *Metrics Dashboards Are Available*, which currently states sessions are not within it.
- **Recorded by**: `make-a-rotated-secret-reach-the-running-service`, which measured the behaviour and recorded it as a non-goal: revoking sessions is a different mechanism from reconciling the password.
