## 1. Record what this change leaves out

- [x] 1.1 Record the backlog entry `bound-application-container-memory`: application containers other than `basis-api` declare no memory limit (`portfolio-web` peaked at 494 MiB), which belongs in each application's repository and in `docs/onboard-an-application.md`, not in this stack.

## 2. Memory limits

- [x] 2.1 In `platform/docker-compose.yml`, give every service `mem_limit` and an equal `memswap_limit` at the values in `design.md`'s table: traefik 192m, postgres 512m, node-exporter 64m, cadvisor 256m, postgres-exporter 64m, prometheus 1g, alertmanager 64m, grafana 1g.
- [x] 2.2 Beside each pair, a comment records the observed peak it was sized from, both hosts, read on 2026-11-30, or for postgres the configuration-and-connections arithmetic and for prometheus the reason it departs from the 2× rule, and cites `openspec/specs/iac-platform-services/spec.md`'s "Shared-Stack Memory Limits Are Sized From Observation".

## 3. Near-limit alert and dashboard

- [x] 3.1 Add `ContainerNearMemoryLimit` to `prometheus_rules` as `design.md` gives it: working set over the limit on `(id, name)`, limit filtered `> 0`, `name!=""` on both selectors, `> 0.9` for 15m, `severity: warning`, with a summary naming the container as `{{ $$labels.name }}` (Compose's `$` escaping, as every existing rule has it).
- [x] 3.2 On the "Container health" dashboard's memory panel, add the working-set and limit series with their legends, and give the existing usage series its legend, as `design.md`'s Dashboard section gives them.
- [x] 3.3 Regenerate the `platform.config-checksum` labels on prometheus and grafana.

## 4. Verify

- [x] 4.1 Provision the working tree: `ansible-galaxy role install -r ansible/requirements.yml -p ansible/roles`, plus anything else README's Local setup marks as per working tree.
- [x] 4.2 `openspec validate --all --strict`.
  - This change passes `--strict`. `--all --strict` fails on all nine main specs for over-long requirement warnings already present on the trunk, so it was also run in the form CI runs (`pr-validation.yml`): `openspec validate --all` 11/11 and `--archived` 75/75 passed.
- [x] 4.3 `python3 -m unittest discover --start-directory .github/tests` from the repository root, including the derived tests. 1816 tests, OK.
- [x] 4.4 `docker compose -f platform/docker-compose.yml config` (with the placeholder environment the CI check uses) parses, and shows `mem_limit` equal to `memswap_limit` on every service. Eight pairs, each equal.
- [x] 4.5 `pre-commit run --all-files`.

## 5. Ship

- [x] 5.1 Open the pull request; let CI run.
  - PR #326; every check passed (validate, ansible-verify; plan and molecule skipped, as nothing under terraform/ or ansible/ changed).
- [x] 5.2 The operator merges, approves production's platform deploy, and confirms the deploy is healthy on both hosts.
  - Merged 2026-11-30T13:26:58Z as `e16066e`; Platform Deploy run 46428507987 succeeded for both `deploy (main-staging)` and `deploy (main-production)`.

## 6. Confirm the effect

- [x] 6.1 On both hosts, `docker inspect` shows `HostConfig.Memory` equal to `HostConfig.MemorySwap` at the designed value on each of the eight platform containers, and every one is healthy.
  - 2026-11-30 ~13:30 UTC, both hosts: `HostConfig.Memory` equals `HostConfig.MemorySwap` at 192m/512m/64m/256m/64m/1g/64m/1g on traefik/postgres/node-exporter/cadvisor/postgres-exporter/prometheus/alertmanager/grafana; all eight are healthy with no restarts and no OOM.
- [x] 6.2 On staging, run a throwaway container with `--memory 64m --memory-swap 64m --restart unless-stopped`, so that its series survive an OOM kill, that holds about 60 MiB resident; `ContainerNearMemoryLimit` reaches Slack naming it after 15 minutes. Then let it allocate past 64 MiB; it is OOM-killed and restarted, `container_oom_events_total` records it, `ContainerRestartingOrOOMKilled` names it, and the host's other containers are unaffected. Remove it (`docker rm -f`); the alerts resolve.
  - 2026-11-30, main-staging. Near-limit half: a 64 MiB probe holding about 56 MiB (ratio 0.938) fired `ContainerNearMemoryLimit` naming it; the operator confirmed it in Slack at 14:29 UTC. OOM half: the probe was OOM-killed and restarted as designed, but `container_oom_events_total` stayed 0, because cAdvisor had no `/dev/kmsg` (fixed by PR #333, merged as `2d7d5ea`), and then `ContainerRestartingOrOOMKilled` still could not fire, because cAdvisor's `container_label_restartcount` started a new series at every restart (fixed by PR #336, merged as `3094e2c`). After both deployed, a 32 MiB probe OOM-killed 6 times counted 5 OOM events on one series, `ContainerRestartingOrOOMKilled` named it, and the operator confirmed the Slack message at 9:07 PM local; every other container on the host stayed healthy. The probe was removed with `docker rm -f`; Slack showed `ContainerNearMemoryLimit` resolved, and `ContainerRestartingOrOOMKilled` resolves once its 10-minute window holds no kill.
- [x] 6.3 On both hosts, Prometheus shows no `ContainerNearMemoryLimit` firing for any container without a limit, and none for a platform service at steady state.
  - 2026-11-30 after the probes were removed: neither host's Prometheus has `ContainerNearMemoryLimit` pending or firing for any container; only Watchdog (and on production the unrelated `TLSCertificateExpiringSoon`) is active, with staging's `ContainerRestartingOrOOMKilled` for the removed probe ageing out of its 10-minute window.

## 7. Archive

- [x] 7.1 Bring the branch back to the freshly fetched trunk. Delete `docs/backlog/size-platform-container-resource-limits.md`. Update `alert-on-swap-utilisation` (its wait is released: limited platform services no longer swap) and `run-langfuse-on-the-platform-stack` (what remains for it to be sized against), and re-check any other entry naming `platform/docker-compose.yml`'s services or `iac-platform-services`. Correct `docs/bootstrap-a-new-host.md`'s mention of this entry as still to do. Archive the change, stage it (`git add -A`), commit the record, and open its own pull request.
  - 2026-11-30: merged `origin/main` into the branch; deleted this change's backlog entry; released `alert-on-swap-utilisation`'s and `bound-application-container-memory`'s wait and dropped `run-langfuse-on-the-platform-stack`'s `design_with`, recording what remains to size against; corrected `docs/bootstrap-a-new-host.md`; archived and staged with `git add -A`. The record's pull request is opened from this commit. The OOM confirmation in 6.2 needed two fixes outside this change's record, PR #333 and PR #336, each merged on its own.
