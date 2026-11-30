# Proposal

## Why

Port 22 is open to the public internet from one operator ISP `/24` on both hosts, at the cloud firewall (`ssh_allowed_cidrs` in each stack's `terraform.tfvars`) and in UFW (`hardening_ssh_allowed_cidrs` in each environment's `group_vars`). Every unattended path — `host-converge.yml`, `platform-deploy.yml`, application deploys — already reaches hosts over the tailnet, and the operator does too, so the public rule serves only as a fallback whose cost is an internet-facing sshd. It is also a rule about *where the operator is* rather than *who they are*. Separately, `sshd` runs on the image's defaults: `PasswordAuthentication` is unset and harmless only because no account has a password, although `iac-host-configuration` assigns SSH hardening to Ansible and `iac-safety-hardening` requires password authentication disabled.

The entry's precondition holds: the converge has run in the pipeline over many production runs since `apply-host-configuration-through-a-gated-workflow`, and the operator decided on 2026-11-30 to close public SSH on both stacks, bootstrapping a new or rebuilt host through a temporarily widened `ssh_allowed_cidrs` merged through the pipeline.

## What Changes

- **Public SSH closes on both stacks.** `ssh_allowed_cidrs = []` in `main-staging` and `main-production`, and `hardening_ssh_allowed_cidrs: []` in `group_vars/staging.yml` and `group_vars/production.yml`. Staging and production are closed by the same merge, staging's apply running unreviewed and production's after the plan is read.
- **The server module accepts an empty `ssh_allowed_cidrs`.** The non-empty validation is removed (its lockout rationale no longer holds: the tailnet admits SSH, and the bootstrap path widens the list deliberately). The inbound TCP/22 rule becomes conditional, like the web rule, because Hetzner rejects an inbound rule with no source. The `0.0.0.0/0` / `::/0` prohibition stays.
- **`hardening` reconciles UFW's public SSH rules to the configured list.** A converge removes any UFW `allow 22/tcp` rule whose source is neither in `hardening_ssh_allowed_cidrs` nor the tailnet range. Without this, closing the list leaves today's `/24` rule on both hosts indefinitely, and a bootstrap's temporary rule is never closed.
- **`hardening` manages `sshd` explicitly.** A drop-in under `/etc/ssh/sshd_config.d/` sets key-only authentication (`PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitEmptyPasswords no`, `PermitRootLogin prohibit-password`), validated before it is installed, reloaded on change, and asserted against `sshd -T`'s effective configuration so that an earlier-sorting drop-in or a missing `Include` cannot leave it inert.
- **The bootstrap path is documented.** `docs/bootstrap-a-new-host.md` and `docs/runbook-rebuild.md` gain the widen → workstation converge (with the operator range passed as an extra variable) → hand to the pipeline → close sequence; their "public SSH still gets you in" and fallback text is corrected, and recovery when the tailnet is unreachable is stated (Hetzner rescue system via the console, or a widened list through the pipeline).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-host-configuration`: *Host Joins a Private Tailnet for Non-Operator SSH Access* stops requiring a public-interface operator rule alongside the tailnet one; *The Address a Converge Connects To Is Selected Per Run* has its rationale corrected (the cloud firewall no longer admits the operator's range in steady state); two requirements are added — *Public SSH Is Closed Outside a Host's Bootstrap* and *The SSH Daemon's Authentication Settings Are Managed Explicitly*.
- `iac-safety-hardening`: *Default-Deny Network Baseline* gains the scenario that an empty SSH source list produces no inbound SSH rule and is accepted.

## Impact

- `terraform/modules/server/` (`variables.tf`, `main.tf`, `tests/`); both stacks' `terraform.tfvars` — a firewall-rule update in place on both servers, no replacement.
- `ansible/roles/hardening/` (tasks, handlers, templates, README, Molecule scenarios); `ansible/inventory/group_vars/{staging,production}.yml`.
- `docs/bootstrap-a-new-host.md`, `docs/runbook-rebuild.md`, `docs/naming-conventions.md`, `ansible/roles/tailscale/README.md`.
- Operator: after merge, the public address no longer answers SSH; `ssh shatynska-main-production` over the tailnet is the only path. A converge that wedges `tailscaled` is recovered through the console's rescue system or a widening pull request, not the ISP range.
- Workstream: this change advances none.
- Coordination: `rename-the-requirements-that-read-narrower-than-they-are` (PR #328, open) modifies *Host Joins a Private Tailnet for Non-Operator SSH Access* to say "every host"; this change's delta adopts that wording and keeps the name. `notice-a-pending-reboot-and-decide-what-does-it` (being drafted) also edits `hardening`; whichever lands second merges the role's task file.
