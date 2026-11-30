# hardening

UFW (default-deny incoming, SSH from the tailnet always and from the public internet only as configured, HTTP/HTTPS opt-in), fail2ban (sshd jail), `sshd`'s authentication settings, unattended security updates with a declared reboot policy, and the pending-reboot metric. Implements `iac-host-configuration`'s "Host-Level Security Owned by Ansible, Cloud Firewall Owned by Terraform", "Public SSH Is Closed Outside a Host's Bootstrap", "The SSH Daemon's Authentication Settings Are Managed Explicitly", "Unattended Security Updates Run Under a Declared Reboot Policy" and "A Pending Reboot Is Published as a Host Metric" requirements.

## Keeping UFW in sync with the cloud firewall

**`terraform/modules/server`'s `hcloud_firewall` resource is not the source of truth for this role's variables, and vice versa.** The two are maintained by hand in two separate places:

- Cloud firewall (what's reachable from the internet at all): that environment's `terraform/stacks/<environment>/terraform.tfvars`'s `ssh_allowed_cidrs` and `web_allowed_cidrs`.
- Host firewall (defense-in-depth on top of whatever the cloud layer already allows): that environment's `ansible/inventory/group_vars/<environment>.yml`'s `hardening_ssh_allowed_cidrs` and `hardening_web_allowed_cidrs`.

The pair is per environment, and both environments must be checked: prod's and staging's `web_allowed_cidrs` are both `["0.0.0.0/0"]` today, but each is its own stack's value, so a change made to one environment's pair says nothing about the other's.

**The SSH pair is the one exception, and only during a host's bootstrap.** Both SSH lists are empty: public SSH is closed and hosts are reached over the tailnet. A bootstrap widens the stack's `ssh_allowed_cidrs` by pull request and passes the same range to that one workstation converge as `-e '{"hardening_ssh_allowed_cidrs": ["<range>"]}'`, never through the environment-wide `group_vars` — see `docs/bootstrap-a-new-host.md` §6.3. The next converge without it removes the rule again.

Whenever either side's CIDR list changes, check the other. Leaving UFW stricter than the cloud firewall silently blocks traffic the cloud layer already permits (this happened once already — see `bootstrap-ansible-host-baseline`'s design.md, Context section for the `web_allowed_cidrs` correction that prompted this note). Leaving UFW looser than the cloud firewall doesn't expose anything new (the cloud layer still blocks it first), but defeats the point of having host-level defense-in-depth at all.

**Deriving the Ansible side from Terraform output is deliberately not done**, though it would remove this drift class entirely. It would make an Ansible run depend on Terraform state and an HCP Terraform token, coupling the two layers that this repository's structure exists to keep separate. The hand-mirror is the accepted cost, and the check above is what holds it. **Revisit if it drifts a second time**: one recurrence is evidence the manual sync does not hold, and would outweigh the coupling objection.

## Tailnet-scoped rules

UFW's default-deny-incoming policy applies to the `tailscale0` interface the same as the public one, so any service meant to be reachable only from tailnet peers needs its own explicit allow rule here, in addition to whatever binds it to the tailnet interface at the application level. Two such rules exist today, both restricted to `100.64.0.0/10` (the tailnet's CGNAT range — not publicly routable, so only authenticated tailnet peers can present it as a source):

- SSH (22) — unconditional, and the only SSH rule a host carries outside a bootstrap. See `connect-platform-deploy-via-tailscale`'s design.md for why this is needed.
- Grafana (3000) — the platform monitoring stack's dashboard, added by `add-platform-monitoring`. Grafana binds to the host's tailnet-literal IP rather than `0.0.0.0`; this rule is what actually lets tailnet peers reach it despite that binding.

## Public SSH rules are reconciled

Every converge removes each UFW rule admitting 22/tcp — with a source or without (read as `Anywhere`), with or without a protocol, or by the `ssh`/`OpenSSH` profile — whose source is neither in `hardening_ssh_allowed_cidrs` nor `100.64.0.0/10`. It runs after the tailnet rule is added and before UFW is enabled. Only port 22 is reconciled; other ports' rules are only added. Because UFW stores a source as the network it denotes, the role first refuses a list entry not written that way (`176.104.184.7/24` rather than `176.104.184.0/24`), which would otherwise be added, then deleted, cutting the run off.

## sshd

`/etc/ssh/sshd_config.d/00-hardening.conf` sets `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitEmptyPasswords no` and `PermitRootLogin prohibit-password` (root stays the converge's login). It is validated with `sshd -t` before it is installed, `ssh` is reloaded immediately when it changes, and the converge then fails unless `sshd -T` reports all four — so a drop-in `sshd` never reads, because `sshd_config` sets the keyword above its `Include` or another drop-in sorts first, is an error rather than a silent pass. The settings are fixed, not variables.

## Unattended updates and what reboots the host

The role installs `unattended-upgrades`, owns `/etc/apt/apt.conf.d/20auto-upgrades` (both periodic switches on), and writes the environment's reboot policy to `/etc/apt/apt.conf.d/52unattended-upgrades-local`, a drop-in that overrides the package's `50unattended-upgrades` without editing it. Which packages are taken stays the package's security-only default.

The policy is two inputs with **no default**, asserted before the role changes anything: an environment written from scratch must decide, because on production an automatic reboot is a scheduled outage of every application on the host. This repository's choice: staging reboots itself at 03:00 UTC, production never does and is rebooted by an operator per `docs/runbook-reboot.md` when the platform's `HostRebootPending` fires.

## The pending-reboot metric

`/usr/local/bin/host-reboot-required-metric` writes `/var/lib/host-metrics/reboot-required.prom` (the directory is the `host_metrics` role's, which runs first):

| Series | Value |
|---|---|
| `host_reboot_required` | `1` while `/run/reboot-required` exists, else `0` |
| `host_reboot_required_first_seen_timestamp_seconds` | present only while `1`: when the writer first saw the marker this boot, kept in `/run/host-reboot-required-metric/` so a later update does not reset it, and cleared by the reboot with the rest of `/run` |

It runs at boot (`host-reboot-required-metric.service`), whenever the marker is created or rewritten (`host-reboot-required-metric.path`), and on every converge. Boot and path activations always replace the file, so its modification time proves this boot's write ran; a converge runs it with `--converge`, which replaces only a file whose content is wrong or which predates the boot, and reports `changed` only then.

It is **not on a timer**, so it is outside "Scheduled Host Units Report Their Own Liveness" and sends no heartbeat. A writer that stops is caught by the platform instead: `HostRebootMetricAbsent` (no series) and `HostRebootMetricNotWrittenSinceBoot` (file older than the boot). One residual is stated rather than closed: a path trigger missed while the host is up leaves `0` until the next converge or boot.

## Variables

| Variable | Default | Description |
|---|---|---|
| `hardening_ssh_allowed_cidrs` | *(required, no default)* | List of networks, in canonical form, allowed to reach SSH (22) on the public interface. `[]` in every environment: public SSH is closed. A bootstrap supplies its range at run time. |
| `hardening_web_allowed_cidrs` | `[]` | List of CIDR strings allowed to reach HTTP/HTTPS (80/443). Empty means closed. |
| `hardening_automatic_reboot` | *(required, no default)* | Boolean: whether the host reboots itself when an unattended update leaves a reboot pending. |
| `hardening_automatic_reboot_time` | *(required when the above is `true`)* | `HH:MM`, host clock (UTC): when that reboot happens. |
| `hardening_apt_cache_valid_time` | `3600` | Seconds an already-fetched package index may be reused for. The first install of a run still fetches, later ones reuse — **except on a host carrying a maintained `apt` update-success stamp, where the module reads a timestamp it never advances and every task fetches as before**. See `defaults/main.yml`. |
