---
kind: change
waits_on: []
design_with: [perform-the-stack-separation-check-that-was-never-run, verify-at-deploy-time-that-what-shipped-is-what-runs]
workstream: deliver-platform-secrets-intact-and-rotate-them-cleanly
recorded_by: make-a-rotated-secret-reach-the-running-service
re_checked: 2026-11-30
---

Rotating a Postgres credential the platform stack delivers can report success while Postgres keeps the old one. `PLATFORM_POSTGRES_USER`/`_PASSWORD` are read by `initdb` only when the data directory is first created, and `PLATFORM_POSTGRES_EXPORTER_PASSWORD` is the password of a role typed into Postgres by hand (`docs/bootstrap-a-new-host.md` §7.5). A rotation recreates the container with the new value and Postgres goes on accepting the old one; for the exporter, the new value is then rejected and metrics stop, which `alert-on-the-exporter-being-unable-to-read-postgres` would surface and nothing else does.

This is the shape `make-a-rotated-secret-reach-the-running-service` closed for Grafana (reconcile the stored credential from the delivered one on every start, failing the start if it cannot), but not its mechanism: Postgres has no pre-start CLI that sets a role's password without a running server, and the exporter's role lives in a database a reconcile would have to authenticate to with the old superuser password, or through the local socket. Until it lands, rotating any of the three also means changing the role's password in Postgres itself, as Appendix A of `docs/bootstrap-a-new-host.md` says.

- **Kind**: It needs a decision on where the reconcile runs (a wrapper around the image's entrypoint, an init container, or a deploy step) and owes an `iac-platform-services` delta.
- **Recorded by**: `make-a-rotated-secret-reach-the-running-service`, whose backlog entry for Grafana also carried these credentials; the change kept to Grafana because Postgres needs a different mechanism.
