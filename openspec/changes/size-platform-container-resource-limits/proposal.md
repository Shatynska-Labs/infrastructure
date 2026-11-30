## Why

No service in `platform/docker-compose.yml` declares a memory limit, so one leaking or misbehaving platform container can take the whole host's memory and with it every application on it; `ContainerRestartingOrOOMKilled` only reports the consequence. The backlog entry `size-platform-container-resource-limits` held this until there was data to size from, and production now has a full 28 days of per-container metrics since `add-platform-monitoring`.

This change advances no workstream. `run-langfuse-on-the-platform-stack` designs with it, and `alert-on-swap-utilisation` waits on it.

## What Changes

- Every service in the shared platform Compose stack declares a memory limit, sized at about twice the higher of production's and staging's observed working-set peaks over each host's 28–29 days of history, rounded up, never below 64 MiB. PostgreSQL is sized from its own configuration and observed connection count rather than its current usage, and Prometheus is given headroom for WAL replay on restart (see `design.md`).
- Each limited service is given no swap beyond its limit, so a service at its limit has a process killed (and is restarted where that is its main process) rather than thrashing the host's shared swap.
- No CPU limit is set on any service (operator decision, recorded in `design.md`).
- A new alert fires when any container that has a memory limit holds its working set above 90% of that limit for 15 minutes, naming the container, so a limit that is too tight is visible before it OOM-kills. This covers application containers that set their own limits, not only platform services.
- The "Container health" dashboard shows each limited container's limit beside its working set and usage.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-platform-services`: adds requirements that every shared-stack service declares a memory limit with no swap beyond it, sized from recorded observation, and extends "Metrics-Based Alerting Covers Host and Service Health" to cover a container approaching its memory limit.

## Impact

- `platform/docker-compose.yml`: a memory limit and swap bound on every service; a new rule in `prometheus_rules`, which means regenerating Prometheus's `platform.config-checksum` label; working-set and limit series on the "Container health" dashboard, which means regenerating Grafana's label.
- `.github/tests/`: static assertions that every service declares a bounded limit and that the new alert selects only named containers that have a limit.
- Deploy: the merge recreates every platform container, Traefik included, so routed applications see a few seconds of unavailability and every application holding a connection to the shared PostgreSQL instance has it dropped, on both staging (`cx23`, 3.7 GiB) and production (`cx33`, 7.5 GiB), which share one Compose file and are deployed by `platform-deploy.yml`'s matrix with no ordering between them.
- The limits total about 3.1 GiB of production's 7.5 GiB. A later platform service, Langfuse in particular, is sized against what remains.
- Application containers' own limits are out of scope. They live in each application's repository, and `portfolio-web` peaked at 494 MiB with none; that is recorded as a backlog entry.
