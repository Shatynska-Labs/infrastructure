## Context

See proposal.md for why. The platform deploy renders `.env` from the stack's GitHub Environment secrets through one escaping point (`render` in the *Render .env from secrets* step of `.github/workflows/platform-deploy.yml`), ships it with `platform/docker-compose.yml` to `/opt/platform`, and the host's generic `app-deploy` runs `docker compose pull && docker compose up -d --wait`. Compose replaces a container only when its service definition's hash moves. `apply-shipped-config-on-deploy` (archived 2026-09-09) made committed embedded configuration move that hash through a committed `platform.config-checksum` label, and its design.md Decision 1 rejected computing that checksum at deploy time because the PR diff would then not show which services a deploy replaces.

Today exactly one embedded configuration interpolates anything: `alertmanager_config`, with `SLACK_WEBHOOK_URL` and `DEADMANSWITCH_URL`. Grafana's admin password reaches the container correctly through `environment:`; Grafana is what ignores it.

## Goals / Non-Goals

**Goals:**

- A rotated value interpolated into embedded configuration replaces the service that interpolates it, and only that service.
- A rotated Grafana admin password is the one Grafana accepts once the deploy finishes, and the previous one is rejected.
- Neither needs a step on the host, and neither touches `app-deploy`.

**Non-Goals:**

- Credentials another service stores once: Postgres's superuser (`initdb` at first boot) and the exporter role's password (typed in by hand). Same shape as Grafana, different mechanism; left in the backlog.
- Comparing running containers with the shipped definition after a deploy (`verify-at-deploy-time-that-what-shipped-is-what-runs`).
- Escaping a value for the YAML it lands in (`escape-a-value-for-the-configuration-it-is-interpolated-into`).
- Asserting the two stacks hold different values (`perform-the-stack-separation-check-that-was-never-run`).
- **Revoking Grafana login sessions on a rotation.** Measured locally on 2026-11-30: a session cookie issued under the old password still answered `/api/user` with `200` after the rotation had recreated the container, while the old password itself got `401`. A leaked password is therefore closed by this change, but a session someone already opened with it stays valid until Grafana expires it (defaults: 7 days inactive, 30 days maximum). Revoking it automatically needs an authenticated call to Grafana after start, which is a different mechanism; it is recorded in the backlog at archive (task 7.4), and until then a leak response includes forcing logout of `admin`'s sessions in Grafana's Server Admin.

## Decisions

### Decision 1: A deploy-time digest of the interpolated values, as a second label

The render step computes, per qualifying service, a digest of the values that service's embedded configuration interpolates, and renders it into `.env` through `render` as `<SERVICE>_SECRET_DIGEST` (today `ALERTMANAGER_SECRET_DIGEST`). The service carries `platform.secret-digest: ${ALERTMANAGER_SECRET_DIGEST}`. A label is part of the hashed definition (measured by `apply-shipped-config-on-deploy`), so a rotation replaces `alertmanager`, and a deploy rotating nothing replaces nothing.

This does not reopen `apply-shipped-config-on-deploy`'s Decision 1. That decision kept the *committed* configuration's checksum committed so the diff shows what a deploy replaces. A secret rotation has no diff at all, so there is nothing for a committed value to show; deploy-time is the only place the value exists. The two labels stay separate: the committed one keeps its static staleness check, and the new one cannot be stale.

Alternatives considered:

- **Move the URLs out of the embedded config** into files Alertmanager reads (`api_url_file`, `url_file`), supplied as Compose secrets sourced from the environment. It would also settle the escaping entry, but whether a changed secret of that kind replaces the container is unmeasured, and if it does not, this reproduces the defect in a new place. Not chosen; still open to the escaping entry, which would have to establish that first.
- **Force-recreate `alertmanager` on every deploy.** Needs `app-deploy` or a per-service flag, restarts Alertmanager (dropping in-flight notification state) on every deploy, and was already rejected in `apply-shipped-config-on-deploy`'s Decision 1.
- **A post-deploy probe of the running config.** Detects, does not fix; and Alertmanager publishes no port, so the probe would have to run on the host.

### Decision 2: The digest's input and form are fixed here

SHA-256, hex, first 12 characters, the same form as `platform.config-checksum`. The input is, for each variable name the service's embedded configurations interpolate, in sorted name order: the name, `=`, the value as the deploy job read it from the secret, and a newline. Names are part of the input so that two values swapping places moves the digest. The set of names is exactly those the service's mounted configs interpolate; a name added to the configuration without being added to the digest is the regression the static tests catch.

**The digest is more widely readable than `.env`, and that is accepted.** cAdvisor runs with its default of exporting container labels as metric labels (`container_label_*`), so the digest reaches Prometheus and every Grafana viewer, as `platform.config-checksum` already does. What it exposes is a 48-bit prefix of SHA-256 over both URLs together, each carrying a vendor-issued random token (Slack's webhook path, the heartbeat check's UUID), so it identifies nothing that can be reversed or guessed. It does reveal *when* a rotation happened, which is not a secret. The workflow never prints it.

**That holds because today's two values are high-entropy, and it is a limit of this design, not a property of the digest.** The digest is unsalted, and the static tests require the label on any future service whose configuration interpolates anything. A low-entropy value interpolated there — a hostname, an address, a port — would be recoverable by brute force from a label every Grafana viewer can read, which the requirement forbids. A change adding such a value has to key the digest with a per-stack secret, or stop cAdvisor exporting this label, before it can satisfy the requirement.

**The digest variable is not added to `platform/.env.example`.** It is derived by the deploy job, never configured by an operator, and `.github/tests` asserts that `GRAFANA_BIND_ADDRESS` is the only variable in that file not backed by a secret. A local `docker compose config` with the variable unset renders an empty label, with Compose's warning.

### Decision 3: Grafana sets its admin password from its environment on every start

The `grafana` service's entrypoint becomes a shell wrapper: pipe the container's own `GF_SECURITY_ADMIN_PASSWORD` into `grafana cli --homepath /usr/share/grafana admin reset-admin-password --password-from-stdin`, and on success `exec /run.sh` (the image's own entrypoint). The value goes over stdin, so it never appears in a process's arguments; `printf` is a shell builtin.

**The wrapper references the variable as `$$GF_SECURITY_ADMIN_PASSWORD` in the Compose file**, so Compose writes a literal `$` and the container's shell expands it at run time. Written with one `$`, Compose would interpolate it from `.env`, where no such name exists, and the reset would fail loudly. Written as `${GRAFANA_ADMIN_PASSWORD}`, Compose would substitute the password into the entrypoint itself, where `docker inspect`, the host's process list and the service-definition hash all carry it in plain text, while every check stays green. The second is the failure the derived tests exist to catch.

Measured locally on `grafana/grafana:13.3.0` (2026-11-30), Compose with this wrapper and a bind-mounted data directory:

| Case | New password | Old / default |
|---|---|---|
| Empty data directory (first boot) | `200` | `admin` → `401` |
| Existing database, password changed, container recreated | `200` | previous → `401` |
| Same password, `up -d` again | `Running`, `200` | — |

Repeated against the committed service definition (task 3.2) on 13.3.0 and, after trunk bumped the pin, on 13.3.1, with the same outcomes; there `up -d --wait` also exited 1 for a password the policy below rejects. On an empty directory the CLI runs the migrations itself and creates the admin user, so first boot needs no special case. In both cases `/api/health` answered within about 5 seconds of `up -d`, well inside the service's 20-second `start_period`.

**The CLI enforces a password policy that the first-boot path does not**: measured, `abc` is rejected and `abcd` accepted (minimum four characters under Grafana's default, where the stricter `password_policy` is off). A secret the policy rejects therefore stops Grafana starting, where today it would be accepted at first boot. This is the loud failure below, not a silent one, and generated secrets are far longer, but it is a new way a deploy can fail.

The wrapper uses `&&`: if the reset fails, Grafana does not start, its healthcheck fails, and `up -d --wait` fails the deploy. A rotation that cannot be applied is red.

Consequence, accepted: the Environment secret is the only source of the admin password. A password changed in Grafana's interface is overwritten on the next start. This is what the dashboard-credential requirement already implies, and it removes the state the backlog entry describes, where the host holds a credential nothing in the repository knows.

Alternatives considered:

- **A post-deploy probe** that logs in with the new password. Detects without fixing, and cannot show the old password is rejected without knowing it.
- **A reset step in `app-deploy`.** Generic across applications; Grafana-specific knowledge does not belong there.
- **Grafana's HTTP API from CI.** Needs the old password to authenticate.

## Risks / Trade-offs

- [An image bump changes `/run.sh`'s path or drops `--password-from-stdin`] → the wrapper fails, Grafana does not start, the deploy is red on the bump's pull request deploy. Loud, not silent. The wrapper's comment names both dependencies.
- [The reset runs on every restart, including `restart: unless-stopped` after a crash] → idempotent (measured); start to healthy was about 5 seconds locally against a 20-second `start_period`.
- [`PLATFORM_GRAFANA_ADMIN_PASSWORD` shorter than Grafana's CLI policy (four characters)] → Grafana does not start and the deploy fails, naming no cause beyond the container's log. The wrapper's comment states the policy so the log line is recognisable.
- [A new interpolated variable is added to `alertmanager_config` without joining the digest] → the static test derives the set from the committed configuration and fails the pull request.
- [A second service gains an interpolating embedded config] → the static test requires that service's label too.
- [A rotation after a leak leaves sessions opened with the leaked password working] → measured, stated as a non-goal above, and documented in the leak response until its own change lands.
- [The first deploy replaces `grafana` and sets production's password to the secret's value] → if anyone changed it by hand, their login changes. Stated in the pull request.

## Migration Plan

Merge deploys to both stacks; `alertmanager` and `grafana` are `Recreated`, everything else `Running`. Rollback is reverting the pull request; the reverted deploy replaces both again and Grafana keeps whatever password it was last set to, which is the secret's value.

## Confirming the effect

On staging, after the merge deploy:

1. The deploy log shows `alertmanager` and `grafana` `Recreated`, the rest `Running`.
2. Rotate staging's `PLATFORM_GRAFANA_ADMIN_PASSWORD`, redeploy: `grafana` `Recreated`; logging in with the new password succeeds and the old one fails (`/api/user` `200` / `401`).
3. Create a second Slack incoming webhook for staging's channel, set it as staging's `PLATFORM_SLACK_WEBHOOK_URL`, redeploy: `alertmanager` `Recreated`, the rest `Running`; a test alert arrives; revoke the old webhook and a second test alert still arrives.
