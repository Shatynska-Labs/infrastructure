## Context

`platform/docker-compose.yml` runs eight services on each host (traefik, postgres, node-exporter, cadvisor, postgres-exporter, prometheus, alertmanager, grafana), and none of them declares a memory or CPU limit. Both hosts run the same file: production on a `cx33` (4 vCPU, 7.5 GiB RAM, 4 GiB swap) and staging on a `cx23` (2 vCPU, 3.7 GiB RAM, 4 GiB swap). Docker runs on cgroup v2 with the systemd driver, and Compose is v5.5.0. Of the application containers, only `basis-api` sets a limit (512 MiB, in its own repository).

The backlog entry required sizing from observed data rather than by guess. The data below was read on 2026-11-30 from each host's Prometheus, which holds cAdvisor's `container_memory_working_set_bytes`, over its full history: 28.0 days on production and 29.0 days on staging. Working set is the figure the kernel's OOM decision rests on; `container_memory_usage_bytes`, which the "Container health" dashboard plots, includes reclaimable page cache. Grafana's usage, for example, peaked at 729 MiB against a working-set peak of 325 MiB, so it overstates what a limit has to hold.

| Service | Production peak (MiB) | Staging peak (MiB) | Higher peak | Limit |
|---|---|---|---|---|
| traefik | 50 | 81 | 81 | 192M |
| postgres | 35 | 51 | 51 | 512M (configuration-derived) |
| node-exporter | 17 | 17 | 17 | 64M |
| cadvisor | 65 | 115 | 115 | 256M |
| postgres-exporter | 21 | 22 | 22 | 64M |
| prometheus | 269 | 185 | 269 | 1G (see below) |
| alertmanager | 23 | 32 | 32 | 64M |
| grafana | 325 | 476 | 476 | 1G |
| **Total** | | | | **3200 MiB ≈ 3.1 GiB** |

Over the same window, production recorded no OOM events in any container, its lowest `MemAvailable` was 5.7 GiB, its peak swap use was 11 MiB, and the highest 5-minute CPU rate of any platform container was 0.10 core (cAdvisor).

## Goals / Non-Goals

**Goals:**

- Bound every platform service's memory, so a single service cannot exhaust the host.
- Base every figure on recorded evidence, kept here so that a later resize starts from it.
- Make a limit that is too tight visible before it OOM-kills.

**Non-Goals:**

- CPU limits.
- Application containers' limits. Those live in each application's repository; a backlog entry records the gap.
- Reserving memory (`mem_reservation`) or sizing the host itself.
- Tuning any service's own memory settings, such as PostgreSQL's `shared_buffers`.

## Decisions

### Memory limits only, no CPU limits

This was the operator's decision. Memory exhaustion is what takes a host down, because the kernel OOM killer picks a victim that can be any process. CPU contention is shared fairly by CFS, and the observed peak is 0.1 core on a 4-vCPU host. A hard `cpus:` cap throttles a service even while the host is idle, which turns a healthcheck or a Prometheus compaction burst into a false failure. That risk is a cost with no matching evidence of harm. CPU saturation remains covered by `HostCPUPressure`.

### Sizing rule: about 2× the higher of the two hosts' peaks, rounded up, floor 64M

This was the operator's choice among 1.5×, 2× and 3×. The limit is the smallest value in the series 64M, 128M, 192M, 256M, 384M, 512M, 768M, 1G that is at least twice the higher working-set peak recorded on either host. Taking the higher host's peak matters because staging peaked above production for Traefik, cAdvisor and Grafana. A limit sized from production alone would have put staging's Grafana (476 MiB) close to a 768M cap. The 64M floor prevents limits so small that an ordinary allocation spike from a Go runtime would kill the container.

Two services depart from the rule, and each states its reason:

- **postgres: 512M, from its configuration and its observed connection count.** It uses 35–51 MiB only because the shared instance holds little, so a limit derived from usage would sit below its own buffer pool. The compose file passes no `-c` flags, so it runs PostgreSQL 18's defaults: `shared_buffers` 128 MB, `max_connections` 100, `work_mem` 4 MB, `hash_mem_multiplier` 2, `maintenance_work_mem` 64 MB, and `autovacuum_max_workers` 3, with `autovacuum_work_mem` falling back to `maintenance_work_mem`. Sizing for all 100 connections at their worst case would come to well over 1 GiB for an instance whose peak, read from postgres-exporter's `pg_stat_database_numbackends`, summed across databases, over the same windows, is **3 backends on production and 4 on staging**. So 512M is derived as follows: 128 MiB of `shared_buffers`, plus about 30 MiB for the postmaster and its auxiliary processes, plus 192 MiB for three autovacuum workers at `maintenance_work_mem`, which leaves about 162 MiB for client backends. At about 10 MiB each (private memory plus one `work_mem` × `hash_mem_multiplier` node), that holds about 16 concurrent backends, four times the observed peak. Growth toward that is what the near-limit alert reports. The comment beside the limit records this arithmetic.
- **prometheus: 1G, not the rule's 768M.** Prometheus is the service that reports on every other service, so an OOM loop here blinds the alerting that would report it. On restart it replays its WAL, which needs more memory than steady state, so a limit fitted to steady state can make a restart fail where steady state succeeded. Its head also grows with every container and application added to the host. Prometheus v3 sets `GOMEMLIMIT` from the cgroup limit automatically (`--auto-gomemlimit`, on by default at ratio 0.9, confirmed in production's `/api/v1/status/flags`), so a limit also makes its garbage collector work harder before the kernel intervenes.

### Compose attributes: `mem_limit` with `memswap_limit` equal to it

Each service gets the service-level pair `mem_limit` and `memswap_limit`, set to the same value. Under cgroup v2 Docker sets `memory.max` from the first and `memory.swap.max` from their difference, so equal values mean no swap. When `memswap_limit` is left unset, Docker allows swap equal to the limit again, so a service at its limit would grow into the shared 4 GiB swap and thrash the disk rather than being killed. That is the failure mode `alert-on-swap-utilisation` waits on this change to settle. With no swap, the kernel OOM-kills a process inside the service's cgroup, and `ContainerRestartingOrOOMKilled` reports the event. Docker does not set `memory.oom.group`, so the process killed is one process, not the whole container. For a single-process service that process is PID 1, so the container exits and `restart: unless-stopped` brings it back. For PostgreSQL the process killed is normally a backend: the postmaster then terminates every other backend and runs crash recovery inside the same container, which is not restarted.

`deploy.resources.limits.memory` was rejected. Compose honours it, but it has no swap counterpart under `deploy:`, so pairing it with the service-level `memswap_limit` splits one decision across two places.

### Near-limit alert

A new rule, `ContainerNearMemoryLimit`, joins `prometheus_rules`:

```
container_memory_working_set_bytes{name!=""}
  / on (id, name) (container_spec_memory_limit_bytes{name!=""} > 0)
  > 0.9
```

The rule holds for 15 minutes at `severity: warning`, and its summary names `{{ $$labels.name }}`. The doubled `$` is the escaping every rule inside the Compose file uses, because Compose would otherwise interpolate `$labels` to empty.

- The `> 0` filter is load-bearing, not tidiness. cAdvisor reports `container_spec_memory_limit_bytes` as `0` for an unlimited container (verified on production for `platform-traefik-1`). Dividing by zero produces `+Inf`, which is greater than 0.9, so without the filter the rule would fire for every unlimited container on the host. The filter drops those series before the division, which is how the spec's "A container with no memory limit raises no near-limit alert" holds.
- `name!=""` on both selectors is required by the existing container-alert rule in the spec and by `.github/tests/test_the_container_alert_names_a_container.py`.
- The two series are matched on `id`, the cgroup path, because both come from the same cAdvisor scrape and `id` identifies a container uniquely, including across recreations. `name` is in the `on` list too, because a one-to-one match under `on (…)` keeps only the listed labels; matching on `id` alone would strip `name`, and the alert could not name its container.
- 90% sustained for 15 minutes keeps a GC sawtooth or a brief spike from paging while still firing well before a slow leak reaches the limit. It applies to any container with a limit, so `basis-api` is covered as well.

### Dashboard

The "Container health" memory panel gains two queries: working set (`sum by (name) (container_memory_working_set_bytes{name!=""})`, legend `{{name}} working set`) and the limit (`container_spec_memory_limit_bytes{name!=""} > 0`, legend `{{name}} limit`). The existing usage query is kept with the legend `{{name}} usage`. Usage includes page cache and, under a limit, sits near it for cache-heavy services such as Grafana and Prometheus. The working-set line is what the alert reads, so it is the line to compare with the limit.

### Config checksums

Editing `prometheus_rules` and `grafana_dashboard_containers` means regenerating the `platform.config-checksum` labels on prometheus and grafana, without which the deploy replaces neither container. The `.github/tests` check names the expected value. Adding `mem_limit` changes each service's definition digest, so every container is recreated on deploy regardless.

## Risks / Trade-offs

- **A limit too tight causes the outage it was meant to prevent.** The mitigations are the 2× margin over a 28–29-day peak on both hosts, the near-limit alert, and an OOM kill that restarts and is alerted rather than wedging silently. Data from 28 days does not include rare events such as Grafana under a heavy dashboard session or Prometheus after a long outage's WAL replay; the Prometheus figure allows for the latter.
- **Staging's limits total about 3.1 GiB of its 3.7 GiB.** Limits are ceilings, not reservations, so they bound each service but not the sum. Staging's actual use is about 1.3 GiB, and `HostMemoryPressure` still covers collective exhaustion. Sizing staging separately would mean two Compose files or per-stack interpolation for a host whose job is to run what production runs. That trade is declined.
- **Deploy recreates every platform container**, Traefik included, on both hosts at once. Routed applications are unreachable for the seconds Traefik takes to restart, and PostgreSQL's recreation drops every application's connection to the shared instance. This is the same exposure as any image bump in this stack.
- **PostgreSQL OOM-killed** would drop every application's connection at once: one killed backend makes the postmaster end all the others and run crash recovery. The shared instance holds no durable application data (`scope-the-shared-database-to-non-durable-data`), and the near-limit alert gives warning first.
- **Sizes go stale** as applications join the host. The recorded figures and the near-limit alert are how a resize is triggered; nothing re-measures them automatically.

## Migration Plan

Merge, which deploys through `platform-deploy.yml` to both stacks; production's row waits for its Environment approval. Rollback is a revert pull request. No data or state migration is involved.

## Open Questions

None.
