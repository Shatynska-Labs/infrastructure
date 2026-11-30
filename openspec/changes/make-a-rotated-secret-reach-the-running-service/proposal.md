## Why

**Rotating a platform secret can report success while the running service keeps the old value.** Two shapes of it are measured, and in both every signal is green:

- **A secret interpolated into an embedded configuration never reaches its container.** Alertmanager's `alertmanager_config` interpolates `SLACK_WEBHOOK_URL` and `DEADMANSWITCH_URL`. The `platform.config-checksum` label that decides replacement is computed from committed text, which a rotation does not move, so `docker compose up -d --wait` leaves Alertmanager running on the old values. Measured on staging 2026-09-16: Alertmanager still pinged the old dead-man's-switch URL eleven hours after a green deploy. Rotating the Slack webhook and revoking the old one would leave alert delivery dead.
- **Grafana stores its admin password once and ignores the delivered one afterwards.** `admin_password` is read only when Grafana's database is created, and that database is on the data volume. Rotating `PLATFORM_GRAFANA_ADMIN_PASSWORD` recreates the container with the new value and leaves Grafana accepting the old one. Measured on staging 2026-09-17: `Recreated`, new value in the environment, `401` for it.

The case that hurts is a rotation after a leak: the leaked credential keeps working, or alerting goes silent, and nothing says so. Today both are closed only by a manual host step (`docs/bootstrap-a-new-host.md` Appendix A, `platform/README.md`), which is the kind of step that is skipped.

This takes up the backlog entries `make-a-rotated-secret-reach-its-inline-config` and `make-a-rotated-grafana-password-reach-grafana`. It advances no workstream; none is open.

## What Changes

- **Each service whose embedded configuration interpolates a deploy-time value carries a second label, computed at deploy time from exactly those values.** The deploy job digests them while rendering `.env` and writes the digest into `.env`; the service's label interpolates it. A rotation moves the label, so Compose replaces that service and no other. Only `alertmanager` qualifies today. The committed `platform.config-checksum` and its static check are unchanged.
- **Grafana reconciles its admin password with the delivered value on every start**, before the server starts, reading it from its own environment over stdin. A rotation replaces the container (its environment moved), and the replacement makes the new password the one Grafana accepts and the old one rejected. A failed reconcile stops Grafana starting, so the deploy's health wait fails rather than reporting success.
- The manual rotation steps for both are removed from `docs/bootstrap-a-new-host.md` Appendix A, `platform/README.md` and the comments in `platform/docker-compose.yml`, and the deploy workflow's notice that says an embedded-config value "replaces no container" is corrected.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-platform-deploy-pipeline`: *A Shipped Configuration Change Is Visible to the Container Runtime* currently states that changing a secret an embedded configuration interpolates does **not** replace the service. That carve-out is replaced by an obligation that it does, for that service alone.
- `iac-platform-services`: *Metrics Dashboards Are Available* gains the obligation that the credential the dashboard interface accepts is the one most recently deployed, not the one it was first created with.

## Impact

- `platform/docker-compose.yml`: a label on `alertmanager`; an entrypoint wrapper on `grafana`; comments.
- `.github/workflows/platform-deploy.yml`: the render step computes and renders one more value; one notice corrected.
- `.github/tests`: static assertions for both mechanisms.
- `docs/bootstrap-a-new-host.md`, `platform/README.md`: manual steps removed.
- **The first deploy after merge replaces `alertmanager` and `grafana`** on both stacks. Grafana's admin password becomes the stack's `PLATFORM_GRAFANA_ADMIN_PASSWORD` value, which it should already be; a password set by hand in the interface since is overwritten.
- `ansible/` and the generic `app-deploy` script are not touched.
- Not covered, and left in the backlog: credentials Postgres stores once (`PLATFORM_POSTGRES_EXPORTER_PASSWORD`, `PLATFORM_POSTGRES_USER`/`_PASSWORD`), confirming after a deploy that what shipped is what runs (`verify-at-deploy-time-that-what-shipped-is-what-runs`), escaping values for the embedded document (`escape-a-value-for-the-configuration-it-is-interpolated-into`), and the cross-host separation check (`perform-the-stack-separation-check-that-was-never-run`).
