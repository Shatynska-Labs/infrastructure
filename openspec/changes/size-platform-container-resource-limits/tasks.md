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

- [ ] 5.1 Open the pull request; let CI run.
- [ ] 5.2 The operator merges, approves production's platform deploy, and confirms the deploy is healthy on both hosts.

## 6. Confirm the effect

- [ ] 6.1 On both hosts, `docker inspect` shows `HostConfig.Memory` equal to `HostConfig.MemorySwap` at the designed value on each of the eight platform containers, and every one is healthy.
- [ ] 6.2 On staging, run a throwaway container with `--memory 64m --memory-swap 64m --restart unless-stopped`, so that its series survive an OOM kill, that holds about 60 MiB resident; `ContainerNearMemoryLimit` reaches Slack naming it after 15 minutes. Then let it allocate past 64 MiB; it is OOM-killed and restarted, `container_oom_events_total` records it, `ContainerRestartingOrOOMKilled` names it, and the host's other containers are unaffected. Remove it (`docker rm -f`); the alerts resolve.
- [ ] 6.3 On both hosts, Prometheus shows no `ContainerNearMemoryLimit` firing for any container without a limit, and none for a platform service at steady state.

## 7. Archive

- [ ] 7.1 Bring the branch back to the freshly fetched trunk. Delete `docs/backlog/size-platform-container-resource-limits.md`. Update `alert-on-swap-utilisation` (its wait is released: limited platform services no longer swap) and `run-langfuse-on-the-platform-stack` (what remains for it to be sized against), and re-check any other entry naming `platform/docker-compose.yml`'s services or `iac-platform-services`. Correct `docs/bootstrap-a-new-host.md`'s mention of this entry as still to do. Archive the change, stage it (`git add -A`), commit the record, and open its own pull request.
