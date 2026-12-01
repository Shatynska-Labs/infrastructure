# `name-the-stack-and-subject-in-every-alert`

**Goal**: every platform alert says which stack it came from and which object it fires about, none is sent with an empty subject or merely because its host routes nothing yet, and each reaches only its own stack's channel. Today an alert's origin is known only from which Slack webhook delivered it, a value nothing checks and that was once found shared between the stacks for weeks; several rules can send a notification with an empty subject; and every new or rebuilt host opens with a false alert.

**Done when**: a test alert provoked through a Prometheus rule on each of `main-staging` and `main-production` (`docs/bootstrap-a-new-host.md` §7.5: lower a threshold, redeploy, revert) arrives in that stack's channel only, and its text names the stack; no rule in `platform/docker-compose.yml` that interpolates a label into its notification can fire with that label empty, as `.github/tests` asserts; a healthy host built from `docs/bootstrap-a-new-host.md` sends no Slack notification between stage 7 and stage 8, while `CertificateExpiryNotObserved` still fires on a host whose Traefik served a certificate and now serves none; and a check that runs without the operator remembering it reports a failure when the two stacks share a per-stack secret or both accept the same value.

**Steps**:

1. `label-every-platform-alert-with-its-stack` — render the stack's name into Prometheus's `external_labels` at deploy time and carry it into every alert's text.
2. `hold-every-alert-to-naming-what-it-fires-about` — exclude the empty value of every label a rule's notification interpolates, and assert it.
3. `quieten-the-certificate-expiry-guard-on-a-host-serving-nothing` — stop `CertificateExpiryNotObserved` firing on a host that routes nothing yet.
4. `perform-the-stack-separation-check-that-was-never-run` — make the check that the two stacks hold and accept different per-stack secrets repeatable.

- **Not in scope**: new alerts for failures nothing reports today (swap, a pending reboot, a scheduled unit's output, the exporter's `pg_up`, outside-in endpoint checks), and making a rotated Postgres credential take effect, which `perform-the-stack-separation-check-that-was-never-run` waits on and `deliver-platform-secrets-intact-and-rotate-them-cleanly` delivers.
- **Open questions**: whether the stacks' separation is worth asserting repeatably, which `perform-the-stack-separation-check-that-was-never-run` leaves to the operator and the last clause of Done when assumes. Whether any rule other than `CertificateExpiryNotObserved`, such as `TextfileMetricsUnreadable` with no application directory present, fires on a host that routes nothing yet; where one does, it is added to step 3.
- **Opened**: 2026-12-01, by the operator, from a grouping of the backlog.
