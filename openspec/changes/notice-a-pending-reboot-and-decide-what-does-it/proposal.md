# Proposal

## Why

From 2026-09-10 to 2026-09-16 both hosts carried `/var/run/reboot-required` for a kernel, `linux-base` and `libc6` update and nothing reported it, until an operator rebooted them by hand. `unattended-upgrades` is installed and enabled by the image rather than by `hardening`, and every `Automatic-Reboot` line is commented out, so security patches install and then do not take effect for an unbounded time while the host looks healthy. `iac-host-configuration` already assigns unattended security updates to Ansible; this change makes that true, decides what reboots each host, and makes a pending reboot visible.

## What Changes

- **`hardening` owns unattended upgrades and states a reboot policy per environment.** It ensures `unattended-upgrades` is installed and enabled and writes its reboot settings explicitly. The policy is a required input with no default, so each environment declares it:
  - **staging** reboots itself, in a nightly window, when an upgrade leaves a reboot pending (`Automatic-Reboot`), which keeps the automatic path exercised;
  - **production** never reboots itself. A reboot there is an outage of every application on the host, so the alert below triggers a documented operator reboot procedure instead.
- **A shared directory for metrics written by host units.** A fixed directory on the host's root disk, created by the converge, which node-exporter's textfile collector reads in addition to `/mnt/main/applications/*/metrics`. It is built in a general form so that `alert-on-a-scheduled-units-own-output` only adds its own file.
- **A pending reboot is published as a metric.** A unit that `hardening` installs writes whether a reboot is pending, and since when, into that directory. It runs at boot and when the reboot marker appears, not on a schedule.
- **The platform alerts on it.** Three rules: a reboot pending longer than staging's automatic window allows, the metric missing, and the metric not written since the host last booted. The last two keep a dead writer from reading as "no reboot pending".
- **An operator reboot procedure**, with commands and a verification step, that the production alert points to.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-host-configuration`: adds requirements for owning unattended upgrades with a declared per-environment reboot policy, for a shared host-units metrics directory, and for publishing a pending reboot as a metric.
- `iac-platform-services`: adds a requirement that the platform collects the host-units metrics directory and alerts on a reboot that has been pending too long and on a pending-reboot metric that is absent or stale.

## Impact

- **Workstream**: none. This change advances no workstream.
- **Ansible**: `ansible/roles/hardening` (tasks, defaults, README, Molecule scenarios), a new small role for the host-units metrics directory, `ansible/playbooks/host-baseline.yml`, both environments' `group_vars`.
- **Platform**: `platform/docker-compose.yml`: a second `--collector.textfile.directory` on node-exporter (the flag is repeatable in the pinned v1.13.1, checked against `--help`), and new alert rules.
- **Docs**: an operator reboot procedure under `docs/`.
- **Tests**: Molecule for `hardening` and the new role; `.github/tests` for the collector flag and alert rules.
- **Two pipelines.** The Ansible half and the platform half are shipped as separate pull requests, Ansible first, so the collector never reads a directory that the converge has not yet created on a host.
- **Backlog**: `alert-on-a-scheduled-units-own-output` (its directory now exists), `close-public-ssh-and-manage-sshd-explicitly` (its "reboot half" pointer) and `hold-every-platform-deploy-for-the-length-of-a-window` (production gets no automatic reboot, so that entry is no longer needed for this) are updated at archive.
