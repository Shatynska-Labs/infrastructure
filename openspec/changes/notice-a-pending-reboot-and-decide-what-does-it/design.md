# Design

## Context

See proposal.md, *Why*. What shapes the approach:

- Both hosts run `ubuntu-26.04` (`terraform/stacks/*/terraform.tfvars`). The image installs and enables `unattended-upgrades`; its `50unattended-upgrades` has every `Automatic-Reboot` line commented out. `hardening` does not mention it today, although `iac-host-configuration`'s *Host-Level Security Owned by Ansible, Cloud Firewall Owned by Terraform* assigns unattended security updates to Ansible.
- node-exporter `v1.13.1` already runs its textfile collector over `/mnt/main/applications/*/metrics`, through its `/:/host/root:ro` mount (`record-basis-api-durable-store`). Its `--help` documents `--collector.textfile.directory` as repeatable (checked 2026-11-30).
- *Scheduled Host Units Report Their Own Liveness* obliges any **timer** a role writes to report each activation to the external heartbeat. `image_prune` is the only such unit today, and its reporter is private to that role.
- Operator decisions, 2026-11-30: one change; staging reboots itself in a nightly window, production does not and gets an alert plus a documented procedure; build the host-units metrics directory in a general form, shared with `alert-on-a-scheduled-units-own-output`.
- A host reboot took about forty seconds on 2026-09-16 and every service came back without intervention (backlog entry for this change).

## Goals / Non-Goals

**Goals:**

- Each environment's reboot behaviour is a committed, reviewed value, not an image default.
- A pending reboot that outlives staging's automatic window is visible in Slack on either host.
- A writer that dies does not read as "no reboot pending".

**Non-Goals:**

- Any automatic reboot of production, and any deploy hold around a reboot (`hold-every-platform-deploy-for-the-length-of-a-window` stays as it is).
- Metrics for `prune-host-images` or a general scheduled-unit reporter (`alert-on-a-scheduled-units-own-output`).
- Changing which packages `unattended-upgrades` takes (its origins stay the image's security-only default).
- Managing `sshd_config` (`close-public-ssh-and-manage-sshd-explicitly`).

## Decisions

### D1. The reboot policy is two required `hardening` inputs, written as a local apt drop-in

`hardening_automatic_reboot` (boolean) and `hardening_automatic_reboot_time` (`HH:MM`, required only when the first is true) have no defaults, so each environment has to declare them. They are asserted in the role's existing first-task position, before anything changes, with the same shape checks the SSH CIDR assertion uses. Staging declares `true` and `"03:00"`; production declares `false`. The host clock is UTC.

The role ensures `unattended-upgrades` is installed and enabled (`20auto-upgrades`: `APT::Periodic::Update-Package-Lists "1"; APT::Periodic::Unattended-Upgrade "1";`) and writes the reboot settings to `/etc/apt/apt.conf.d/52unattended-upgrades-local`. That file sorts after the package's `50unattended-upgrades` and overrides it, without editing the file the package owns. Production's file sets `Unattended-Upgrade::Automatic-Reboot "false";` explicitly rather than omitting it, so the committed value is what holds even if a future image changes its default. Staging also sets `Automatic-Reboot-WithUsers "true"`, since an operator session left open must not block the window indefinitely.

"Enabled" means those two switches in `20auto-upgrades`. It deliberately does not extend to `APT::Periodic::Enable "0"`, or to a later-sorting file that sets either switch to `"0"`. Ubuntu's server image ships neither. Overriding them means writing a file that sorts last, which would also override any operator's deliberate local disable. Molecule's container image does set `APT::Periodic::Enable "0"`, so in Molecule "enabled" is asserted as configuration, not as a periodic run. (Recorded during `build` review, 2026-11-30.)

*Alternatives.* A default of `false` was rejected because an environment written from scratch would then silently take a policy nobody chose, which is the gap `hardening_ssh_allowed_cidrs` was made required to close. Editing `50unattended-upgrades` in place was rejected because a package upgrade then raises a conffile prompt that blocks unattended runs.

### D2. The host-units directory is `/var/lib/host-metrics`, created by a new `host_metrics` role

It sits on the root filesystem: a host fact such as a pending reboot must stay readable when the data volume fails to mount, which is exactly when a reboot has just happened. It is root-owned, `0755`. A role of its own, `host_metrics`, creates it; `host-baseline.yml` runs it before `hardening`, and `.github/tests` asserts that order. `image_prune` will need the same ordering later, without depending on `hardening`.

node-exporter gains a second `--collector.textfile.directory=/host/root/var/lib/host-metrics`. The path is fixed, not a glob, so a host where the directory is missing raises the existing `TextfileMetricsUnreadable` rather than silently reading nothing. That rule's description, which names only the application directories, is widened to cover both.

*Alternatives.* `/mnt/main/applications/host/metrics` would need no collector change, but it files a host fact as an application and depends on the volume. Having `hardening` create the directory would make every later writer depend on `hardening`.

### D3. The writer is event-triggered: a oneshot service started at boot and by a path unit

`host-reboot-required-metric.service` (`Type=oneshot`, `WantedBy=multi-user.target`) runs `/usr/local/bin/host-reboot-required-metric`. `host-reboot-required-metric.path` (`PathChanged=/run/reboot-required`) triggers the same service whenever the marker is created or rewritten. The script writes `/var/lib/host-metrics/reboot-required.prom` atomically (temporary name, `chmod 0644`, rename) with:

- `host_reboot_required` — `1` or `0`;
- `host_reboot_required_first_seen_timestamp_seconds` — present only while `1`.

The first-seen time is kept in `/run/host-reboot-required-metric/first-seen`. `/run` is a tmpfs, so a reboot clears it: a later rewrite of the marker keeps the first observation (spec: *The first observation is kept while the reboot stays pending*), and a new boot starts fresh. The `host_` prefix keeps these out of node-exporter's own `node_` namespace.

The script has two modes:

- **Boot and path activations** run it with no argument, and it always replaces the file. A boot write therefore advances the file's modification time even when the value is unchanged, which `HostRebootMetricNotWrittenSinceBoot` (D4) depends on.
- **Every converge** runs it with `--converge`. It skips the write only when the rendered content matches the existing file **and** that file's modification time is after the boot time (`btime` in `/proc/stat`). Otherwise it replaces the file. It prints whether it replaced it, and the task's `changed_when` reads that.

Once first-seen persists in `/run`, the content is deterministic. A converge over a correct file written since boot is therefore a no-op, and idempotence holds. A converge corrects both a file the path trigger left stale and a boot write that did not happen. The script is run directly rather than through `systemctl start`, so that its output reaches the task.

*Alternatives.* A timer every few minutes would detect a dead writer through its heartbeat, but it falls under *Scheduled Host Units Report Their Own Liveness*. That means building a reporter outside `image_prune` (the scope of `alert-on-a-scheduled-units-own-output`) and adding a heartbeat check that fires every few minutes. An apt `DPkg::Post-Invoke` hook was rejected: it ties the writer to apt, and it misses a marker created by anything else. Leaving the age to the alert's `for:` was rejected because every later update would reset it, and so would a Prometheus restart outside its outage tolerance.

### D4. Three alert rules, all `warning`, in the inline `prometheus_rules`

- `HostRebootPending`: `host_reboot_required == 1 and (time() - host_reboot_required_first_seen_timestamp_seconds) > 30 * 3600`. The description points to `docs/runbook-reboot.md`. The alert does not name the host in its text. No label carries the host's name: `instance` is `node-exporter:9100` on both hosts, `node_uname_info`'s `nodename` is the container's ID, and no stack name reaches the compose file. As with every existing host alert, the host is identified by its stack's own Slack channel. Operator decision, 2026-11-30, during `build`. A stack label for every platform alert is the backlog entry `label-every-platform-alert-with-its-stack`. Thirty hours is set by staging's worst case: `apt-daily-upgrade.timer` fires around 06:00 with up to 60 minutes of random delay, and the reboot is at the next 03:00, roughly 21 hours later. The margin covers a slow upgrade run. On production the same rule is the procedure's trigger.
- `HostRebootMetricAbsent`: `absent(host_reboot_required)` for 30m. Each host's Prometheus scrapes only its own node-exporter, so `absent()` is per host.
- `HostRebootMetricNotWrittenSinceBoot`: `node_textfile_mtime_seconds{file=~".*/reboot-required.prom"} < on() node_boot_time_seconds` for 15m. This catches a boot activation that did not run (a unit disabled, or a script failing before its rename), which would otherwise leave the previous boot's `1` in place, or an old `0`. The `file` label carries the full path as node-exporter sees it. I checked this 2026-11-30 against a local `prom/node-exporter:v1.13.1` with this directory mounted: `node_textfile_mtime_seconds{file="/host/root/var/lib/host-metrics/reboot-required.prom"}`. The service is ordered `After=time-sync.target`. That is best-effort: the target is passive and reached when timesyncd starts, not when the clock is synchronised. A clock stepped forward after boot can still make a boot write look older than the boot, until the next converge rewrites the file. On these VMs the clock is close at boot. (Corrected during `build` review, 2026-11-30.)

The residual is a path trigger that does not fire while the host is up: the metric stays `0` until the next boot or the next converge, which rewrites it (D3). systemd path units are inotify-based and that failure is not expected. Detecting it between converges would need the timer from D3's alternatives, so it is stated rather than closed. A merge touching `ansible/` converges both hosts, so the window is bounded by how often that happens rather than by the next production reboot.

**Staging and a marker not created by `unattended-upgrades`.** The 30-hour bound holds for a marker the daily upgrade run creates. A marker created another way, for example by an operator's manual `apt upgrade` after that day's run, waits at least for the next run. Whether `unattended-upgrades` reboots on a marker that already exists when it has nothing to upgrade is not established for 26.04's version. If it does not, staging stays pending until the next security update and `HostRebootPending` fires there. That is correct, because staging then really is unpatched. The runbook therefore says: when the alert fires on staging, reboot it by hand as on production. Task 6.3 records which behaviour staging shows.

### D5. Ship in two work pull requests, Ansible first, with tests derived once per half

If the collector flag and rules merged with the Ansible half, `platform-deploy.yml` and `host-converge.yml` would start on the same merge, and nothing orders them, so the platform could deploy against a host the converge has not reached yet. That would fire `TextfileMetricsUnreadable` and `HostRebootMetricAbsent` to Slack against a host that is merely not converged yet. The first pull request carries the `ansible/` half and the procedure. The second carries `platform/` and its `.github/tests`, and is opened once the operator confirms both hosts converged.

Each half gets its own test derivation. Derived tests sit on the branch before their implementation, so platform-half tests derived up front would make PR 1's required `.github/tests` check red. The first derivation, before PR 1's implementation, covers the three `iac-host-configuration` requirements. The second, dispatched against this same committed plan after PR 1 has merged and before PR 2's implementation, covers *A Pending Host Reboot Is Alerted On*. Both write into this change's `test-plan.md`, the second appending a section of its own.

### D6. The operator procedure is `docs/runbook-reboot.md`

A short runbook: what the alert means, how to see what is pending (`cat /run/reboot-required.pkgs`), how to choose a time, and the reboot itself as root over the tailnet (`ssh -i ~/.ssh/shatynska-root root@main-production systemctl reboot`; operator accounts hold no `sudo`). The verification step checks that `/run/reboot-required` is absent, `docker ps` shows every container healthy, `/mnt/main` is mounted and the alert has resolved. Commands are given per workstation OS where they differ. It names staging's automatic window so an operator does not reboot staging by hand for nothing. It also says that the alert firing on staging means the window did not clear the pending reboot (D4), so staging is then rebooted by hand like production.

## Risks / Trade-offs

- [Staging reboots itself while someone is testing on it] → The window is 03:00 UTC, and staging carries no production traffic. The time is a committed value, changed by a reviewed pull request.
- [Staging's reboot time is moved and the 30-hour threshold no longer fits] → The threshold is derived in D4 from the window's position, and `group_vars/staging.yml` cites it next to the time.
- [An automatic reboot fails to bring a service back] → The existing container, scrape-target and heartbeat alerts cover a service that does not return, and staging is where this is seen first.
- [The path unit misses a marker on a running host] → Stated in D4. The next converge or boot corrects it (D3).
- [Production reboots stay manual and may be deferred] → The alert keeps firing until the reboot is done, and grouped Slack alerts re-notify on Alertmanager's repeat interval.

## Migration Plan

1. PR 1 (`ansible/`, `docs/runbook-reboot.md`): merge, then both stacks converge unattended on the merge (no GitHub Environment requires a reviewer, per AGENTS.md since the trunk's `ef47a5b`). After both converge, check on each host that `/var/lib/host-metrics/reboot-required.prom` exists and that `/etc/apt/apt.conf.d/52unattended-upgrades-local` carries that environment's policy.
2. PR 2 (`platform/`): merge after step 1 is confirmed; `platform-deploy.yml` deploys both stacks.
3. Rollback: revert PR 2 to drop the alerts, or PR 1 to drop the policy. Reverting PR 1 leaves the drop-in on the host, since a converge removes nothing it no longer declares, so a revert also needs the file deleted or set back by the role.
