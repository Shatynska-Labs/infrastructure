# `host_metrics`

Creates `/var/lib/host-metrics`, the one directory into which units defined by this repository's roles write metrics for the platform's textfile collector. Satisfies "Host Units Write Metrics Into One Shared Directory on the Root Disk" in `openspec/specs/iac-host-configuration/spec.md`.

| | |
|---|---|
| `/var/lib/host-metrics` | `root:root`, `0755`, on the root filesystem |

It runs before every role that writes into the directory; `ansible/playbooks/host-baseline.yml` places it ahead of `hardening`, and `.github/tests` asserts that order.

## Why the root filesystem

A host fact must stay readable when the platform data volume fails to mount, and a host that has just rebooted is when that happens. Application metrics live on the volume, under `/mnt/main/applications/<app>/metrics`, because they describe the application's data; these describe the host.

## The contract a writer implements

The same contract *A Backed-Up Store's Backup Age Is Alerted On* (`openspec/specs/iac-platform-services/spec.md`) states for application metrics:

- **Atomic.** Write to a name not ending in `.prom` in this directory, then rename it into place, so the collector never reads a partial file.
- **Readable by others**, `chmod 0644`: node-exporter runs as `nobody`.
- **`# HELP` and `# TYPE` lines byte-identical across every file emitting that name, or omitted.** Differing help text is a read error that drops the file's series.
- **One file per writer**, named for it. Two files emitting the same series are dropped silently except for node-exporter's gathering-error counter.

## Writers

| File | Written by |
|---|---|
| `reboot-required.prom` | `hardening`'s `host-reboot-required-metric` (see that role's README) |

The path is a literal, not a variable: `platform/docker-compose.yml`'s `--collector.textfile.directory` names it, and so does every writer.
