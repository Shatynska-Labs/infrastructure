Two steps this change owes are not in this list, because they happen after the commit that writes this file and so could never be ticked in it: removing the branch and removing the working tree, locally and on the remote, once the record's own pull request has merged and every other pull request this change opened has merged. The archive step itself is task 7.5 below and is unaffected.

## 1. Derived tests

Written by an author other than whoever implements sections 2–4, from this change's two delta specs, before implementation. Test command: `python3 -m unittest discover --start-directory .github/tests`, run from the repository root; test-path glob `.github/tests/*.py`. The Terraform and Molecule rows of `AGENTS.md`'s testing table do not apply: no Terraform module or Ansible role changes. Shared test arrangement: none, so every piece of arrangement is declared in the test file and listed in `test-plan.md`.

What is fixed here rather than left to the author: the label name `platform.secret-digest` and the digest's input and form (`design.md` Decision 2), because both are invisible from the requirement and two authors must agree. What the suite cannot reach, and the author should not try to: whether Grafana actually accepts the new password and rejects the old one, which is a property of a running container (`design.md` Decision 3 records the measurement; section 7 confirms it on staging).

- [x] 1.1 Assert that every service whose mounted `configs:` interpolate a variable carries a `platform.secret-digest` label whose value interpolates one deploy-time variable, discovering those services and names from `platform/docker-compose.yml` rather than from a list; and that no service whose configs interpolate nothing carries it. Detection follows Compose's own interpolation syntax: `${NAME}` (with or without a default or error suffix) and bare `$NAME` count; `$$` is a literal and does not, so `prometheus_rules`' `$$labels` must not make `prometheus` qualify. Verify it fails against a copy in which `prometheus_config` gains a `${...}` and `prometheus` no label, against one where it gains a bare `$NAME`, and against a copy adding the label to `postgres`; and that it passes on the committed file.
- [x] 1.2 Assert the deploy workflow's render step computes each such variable from exactly the names that service's configs interpolate, in the form Decision 2 fixes, and writes it through `render`. Verify it fails against a copy of `alertmanager_config` interpolating a third name the step does not digest, and against a copy writing the variable into `.env` other than through `render`.
- [x] 1.3 Assert no line of the workflow prints the digest variable. Verify against a copy that echoes it.
- [x] 1.4 Assert the `grafana` service, on every start, sets its admin password from its own environment before starting the server, passes the value over stdin rather than as an argument, and starts the server only if that succeeded; and that its entrypoint and command reference the container's variable `$$`-escaped and contain no `.env` interpolation (`${...}` or bare `$NAME` that Compose would substitute). Verify it fails against a copy that passes the value as an argument, one that starts the server regardless (`;` in place of `&&`), and one that writes `${GRAFANA_ADMIN_PASSWORD}` into the wrapper.
- [x] 1.5 Run the whole suite and confirm it is green apart from the assertions sections 2–3 have not yet satisfied. Commit the derived tests and `test-plan.md` exactly as written, tests only.

## 2. Deploy-time digest for interpolated values

- [x] 2.1 In `.github/workflows/platform-deploy.yml`'s *Render .env from secrets* step, compute `ALERTMANAGER_SECRET_DIGEST` per Decision 2 from `DEADMANSWITCH_URL` and `SLACK_WEBHOOK_URL`, and render it through `render`. The step is already held by `test_the_rendered_env_survives_its_parser.py` to contain no `$(` or backtick and to write `.env` only through `render` calls, and `test_nothing_but_the_assignment_emits_the_escaped_value` there flags any `printf` or `echo` expanding a step `env:` name; so compute the digest before the write block from a here-string, for example `read -r digest _ < <(sha256sum <<<"DEADMANSWITCH_URL=${DEADMANSWITCH_URL}"$'\n'"SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}")`, then `render ALERTMANAGER_SECRET_DIGEST "${digest:0:12}"`. Do not add the variable to `platform/.env.example` (Decision 2). Verify by tasks 1.2 and 1.3 and the existing suite passing.
- [x] 2.2 Add `platform.secret-digest: ${ALERTMANAGER_SECRET_DIGEST}` to `alertmanager`'s labels in `platform/docker-compose.yml`, beside `platform.config-checksum`, with a comment saying what each label covers and why the second is computed at deploy time. Verify by task 1.1 passing.
- [x] 2.3 Replace the comment above the `deadmansswitch` receiver that says a rotation does not reach the container, and correct the render step's notice that says a value interpolated into an embedded configuration "replaces no container". Verify by reading the diff: nothing in either file still says a rotation is not applied.
- [x] 2.4 Confirm locally that the label moves only `alertmanager`'s hash: `docker compose config --hash='*'` over `platform/docker-compose.yml` with a dummy `.env`, then again with one URL changed, diffing the two. Verify exactly one line differs.

## 3. Grafana reconciles its admin password on start

- [x] 3.1 Give `grafana` in `platform/docker-compose.yml` the entrypoint Decision 3 specifies, with a comment naming its two dependencies on the image (`/run.sh`, `--password-from-stdin`), the four-character policy, and that a password changed in the interface is overwritten. Replace the comment on `GF_SECURITY_ADMIN_PASSWORD` that says the value is read only at first boot. Verify by task 1.4 passing.
- [x] 3.2 Repeat Decision 3's measurement against the committed service definition rather than the scratch one: first boot, rotation, same-value restart, a three-character password failing to start, and a session issued before a rotation still answering afterwards. Verify the outcomes match the table, the policy line and the session non-goal, and that `docker inspect` of the container shows no password in its entrypoint or command.

## 4. Documentation

- [x] 4.1 In `docs/bootstrap-a-new-host.md` Appendix A, remove the host step that completes a Grafana rotation and the table cell pointing at it, and say that a rotation is a secret change and a deploy. State there that a rotation in response to a leak also forces logout of `admin`'s existing sessions (Server Admin → Users → admin → Sessions), since sessions survive it (design.md, Non-Goals). Verify `git grep reset-admin-password -- ':!openspec' ':!docs/backlog'` finds only the compose wrapper.
- [x] 4.2 In `platform/README.md`, replace the paragraph telling the operator to force a replacement by hand after rotating an interpolated value. Verify the README no longer instructs a manual step for either rotation.

## 5. Verification

- [x] 5.1 Run `python3 -m unittest discover --start-directory .github/tests` and confirm it passes.
- [x] 5.2 Run `pre-commit run --all-files` and confirm it is clean, with the working tree provisioned per `AGENTS.md`.
- [x] 5.3 Run `openspec validate make-a-rotated-secret-reach-the-running-service --strict` and confirm it passes.
- [x] 5.4 Commit, dispatch the change's code review over the committed diff, and record the verdict; fix and re-review within three rounds until it clears.

## 6. Ship

- [ ] 6.1 Open the pull request, stating that the first deploy replaces `alertmanager` and `grafana` on both stacks and that Grafana's admin password becomes each stack's secret value; wait for the operator's confirmation that CI passed, that it merged and that both deploys are healthy.
- [ ] 6.2 Read both deploy logs: `alertmanager` and `grafana` `Recreated`, every other service `Running`. Report any other outcome rather than proceeding.

## 7. Confirm and archive

- [ ] 7.1 With the operator, rotate staging's `PLATFORM_GRAFANA_ADMIN_PASSWORD` and redeploy; confirm `grafana` `Recreated`, `/api/user` `200` for the new password and `401` for the old one.
- [ ] 7.2 With the operator, set staging's `PLATFORM_SLACK_WEBHOOK_URL` to a second webhook for the same channel and redeploy; confirm `alertmanager` alone `Recreated`, a test alert arrives, the old webhook is revoked, and a second test alert still arrives.
- [ ] 7.3 Bring the branch back to the freshly fetched trunk.
- [ ] 7.4 Sweep `docs/backlog/`: delete `make-a-rotated-secret-reach-its-inline-config` and `make-a-rotated-grafana-password-reach-grafana`; remove them from every other entry's `design_with`; revise `verify-at-deploy-time-that-what-shipped-is-what-runs`, `escape-a-value-for-the-configuration-it-is-interpolated-into` and `perform-the-stack-separation-check-that-was-never-run` where they describe the rotation defect as current; record an entry for the Postgres-stored credentials (`PLATFORM_POSTGRES_EXPORTER_PASSWORD`, `PLATFORM_POSTGRES_USER`/`_PASSWORD`), which the Grafana entry carried and this change leaves, and one for revoking Grafana sessions on a rotation (design.md, Non-Goals). In the same commit, update `docs/runbook-rebuild.md`'s rehearsal paragraph, whose last sentence points at `make-a-rotated-secret-reach-its-inline-config`, to name this change instead.
- [ ] 7.5 Archive the change, stage the move (`git add -A`), commit the record with the backlog sweep, and open its own pull request.
