# Design

## Context

Two layers gate SSH: the Hetzner cloud firewall (Terraform, `terraform/modules/server`) and UFW (Ansible, `hardening`). Both admit `176.104.184.0/24` on the public interface; UFW additionally admits `100.64.0.0/10` for the tailnet, which the cloud firewall does not see because tailnet traffic arrives encapsulated (WireGuard over UDP, outbound-initiated). Every non-operator path and the operator's own `~/.ssh/config` already use the tailnet. The backlog entry `close-public-ssh-and-manage-sshd-explicitly` names what must not break: the first converge of a new or rebuilt host, which is the run that joins the tailnet and so cannot travel over it.

Operator decisions, 2026-11-30: close public SSH on both stacks; bootstrap through a temporarily widened `ssh_allowed_cidrs` merged through the pipeline.

## Goals / Non-Goals

**Goals:** no public SSH rule at either layer in steady state; a documented, pipeline-only way to open it for a bootstrap and to close it again; `sshd`'s authentication settings owned by `hardening` and asserted.

**Non-Goals:** automating the bootstrap (e.g. joining the tailnet from cloud-init — rejected below); changing fail2ban; managing root's `authorized_keys` (`manage-root-authorized-keys-from-a-role`); unattended-upgrades reboots (`notice-a-pending-reboot-and-decide-what-does-it`); renaming the tailnet requirement (`rename-the-requirements-that-read-narrower-than-they-are`).

## Decisions

### 1. Remove the module's non-empty validation; make the SSH rule conditional

The validation existed so that a firewall with no SSH rule could not lock the operator out. With the tailnet admitting SSH independently, an empty list is the intended posture, not a mistake. The rule becomes `dynamic "rule"` over `length(var.ssh_allowed_cidrs) > 0 ? [22] : []`, mirroring the web rule — an inbound Hetzner rule with an empty `source_ips` is rejected by the API, so passing `[]` through the static rule would fail at apply, not at plan. The `0.0.0.0/0`/`::/0` validation is unchanged. The variable keeps no default: a caller still states its posture, now possibly as `[]`.

*Alternative:* keep a validation requiring an explicit opt-in flag for empty. Rejected: a second variable restating what `[]` already says, with no failure it prevents.

The existing `plan_rejects_empty_ssh_allowed_cidrs` test asserts the removed behaviour and becomes obsolete; it is removed with the validation, in the implementation commit, and the test plan names it.

### 2. UFW public SSH rules are reconciled, not only added

`hardening` today only adds rules, so emptying `hardening_ssh_allowed_cidrs` would leave the `/24` rule on both hosts indefinitely — invisible behind a closed cloud firewall, but a host firewall that no longer says what the repository says, and a bootstrap's temporary rule that nothing ever removes. The role reads its rules (`ufw show added`, whose lines are the `ufw allow …` commands that created them) and selects every allow rule that admits 22/tcp — whether it names a source or not (a source-less rule is treated as source `Anywhere`, which is never in the list), names a protocol or not, or names the `OpenSSH`/`ssh` profile — and deletes each whose source is neither in `hardening_ssh_allowed_cidrs` nor `100.64.0.0/10`. **Sources are compared canonically**: the role's first assertion is extended to reject a list entry that is not a valid network in canonical form (host bits clear, as UFW stores it), so a run-time range like `176.104.184.7/24` fails before anything changes instead of being added, then not recognised, then deleted before `Enable UFW` — which would cut the bootstrap converge off and make every run non-idempotent. Both sides are then compared in UFW's own form, which also drops a single address's `/32` or `/128` — a `/32` entry is canonical, but UFW prints `203.0.113.7`, and comparing the two strings deletes the rule just added (found in code review, covered by the `reconcile-single-address-and-rule-shapes` scenario). Rule lines are tokenised by a role filter plugin rather than matched by regexes, so ranges, lists and comments are read correctly and a source port of 22 is not mistaken for SSH. Scope is deliberately port 22 only: reconciling every port would make the role responsible for rules other roles or operators added, which is a larger decision than this change.

*Alternative:* an explicit `hardening_ssh_retired_cidrs` list to delete. Rejected: the bootstrap passes its range as an extra variable, so nothing committed would know to retire it.

The deletion runs before `Enable UFW`, and the tailnet rule is added before it, so at no point in a converge over the tailnet is the connection's own rule absent.

### 3. Bootstrap: widen at the cloud firewall through the pipeline, pass the range to the converge as an extra variable

Sequence for a new host (§4/§6 of `docs/bootstrap-a-new-host.md`) and a rebuild (`docs/runbook-rebuild.md` phases 4–8):

1. A pull request sets that stack's `ssh_allowed_cidrs` to the operator's range — for a rebuild, the same pull request that sets `server_enabled = true`. The pipeline applies it.
2. The workstation converge passes `-e '{"hardening_ssh_allowed_cidrs": ["<range>"]}'`, so UFW admits the same range for that run. Extra variables outrank `group_vars`.
3. The converge is handed to the pipeline as today (converge key, `workflow_dispatch`); that converge runs with the committed `[]` and removes the temporary UFW rule (Decision 2).
4. A pull request returns `ssh_allowed_cidrs` to `[]`.

For a rebuild by replacement (the runbook's route that enters at phase 5), there is no phase-4 pull request, so the widening is a pull request of its own before phase 7; phase 4's statement that the net change to `terraform.tfvars` is zero is restated, since the widening and closing pull requests now bracket it. Omitting the `-e` on a first converge is the costly mistake: `hardening` enables UFW with only the tailnet rule before `tailscale` joins, and the host may then be reachable only through rescue mode — §6.3 and phase 7 say so beside the command.

**The cloud-firewall list being empty outside the window is enforced by procedure, not by a static check.** A widened list on the trunk is correct during a bootstrap and is indistinguishable in a committed file from one left open, so a `.github/tests` assertion would block the procedure this decision prescribes. A forgotten closing pull request fails safe — UFW is closed by the next converge (Decision 2) — and task 5.3's confirmation reads the effect directly. The environment-wide `group_vars` list, which is never widened, is asserted statically.

`group_vars` is **not** widened. It is environment-wide, so widening it would open UFW on every host in the environment and, by the converge trigger, start a pipeline converge against a host that is not yet on the tailnet. The two layers therefore differ during the window (cloud open, committed UFW list empty), which is the safe direction: the extra variable closes the gap only for the run that needs it. The `group_vars` comment stating that the two lists mirror each other is amended to say they mirror in steady state and why the bootstrap window is the exception.

*Alternatives:* (a) the Hetzner console with `tailscale up` typed by hand — rejected by the operator; also impossible as stated, since root has no password and the console needs a login. (b) cloud-init joining the tailnet at creation — puts the auth key in `user_data` and Terraform state, and changing `user_data` forces replacement of the existing servers.

### 4. Recovery when the tailnet is unreachable

The ISP range was the fallback for a converge that wedges `tailscaled`. After this change a widening pull request alone does not help, because UFW on the installed system no longer admits the range. Recovery is Hetzner's rescue system, documented in the bootstrap guide's §6.3a and the runbook: enable rescue in the console (it shows a one-time root password), reboot into it, and work from the console's terminal, which the cloud firewall does not gate. A first converge that fails after `hardening` but before `tailscale` joins is the exception: its run was given the operator range as an extra variable (Decision 3), so with the cloud firewall still widened it is re-run exactly as today. The backlog entry's claim that "the recovery path is Hetzner's console" is corrected to name rescue mode, because the installed system's root has no password.

### 5. `sshd` drop-in

`hardening` writes `/etc/ssh/sshd_config.d/00-hardening.conf` (root, `0644`) with `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitEmptyPasswords no`, `PermitRootLogin prohibit-password`. `00-` because `sshd` takes the first value it reads for a keyword and Ubuntu's cloud images ship `50-cloud-init.conf`, which may set `PasswordAuthentication`. `PermitRootLogin prohibit-password`, not `no`: root is `ansible_user` and the bootstrap's login (`docs/bootstrap-a-new-host.md` §4.3); moving the converge off root is out of scope.

The role ensures `openssh-server` is installed (a no-op on any host reached over SSH; in Molecule's container it provides `sshd`), which keeps the scenario's precondition in the role rather than in a prepare step. That install is placed after `Ensure UFW is installed` — hence after the role's first assertion, so a refusal still precedes every change to the host (*A Role's Absent Required Input Is Reported by Name*), and the UFW install stays the first bounded fetch the default scenario characterises — and it carries `update_cache: true` with `cache_valid_time: "{{ hardening_apt_cache_valid_time }}"` (*A Converge Bounds How Often It Re-Fetches the Package Index*). The file is validated with `sshd -t -f %s` before installation (statically checked: the settings are fixed, so no input exercises the rejection); a change notifies a handler reloading `ssh`, and `meta: flush_handlers` runs immediately afterwards — `sshd -T` reads files, not the running daemon, and a reload left pending when a later task fails would never be re-notified, since the drop-in reads as unchanged on the next run. Molecule's evidence comes from its Ubuntu 22.04 image while the hosts run a newer release, so the override scenario plants its own `PasswordAuthentication yes` drop-in rather than relying on what the image ships. A following task reads `sshd -T` and asserts the four effective values, so an inert drop-in (no `Include` in `sshd_config`, or an earlier file overriding it) fails the converge instead of passing silently. The settings are fixed in the role, not variables: there is no environment that wants password SSH.

### 6. Rollout order

One merge closes both stacks. The Terraform apply (firewall rule removed) and the converge (UFW reconciled, `sshd` drop-in) are independent workflows; neither depends on the other running first, because the tailnet path is unaffected by both. Staging's apply runs unreviewed; production's waits for its plan to be read.

## Risks / Trade-offs

- **A converge that wedges `tailscaled` leaves rescue mode as the only way in.** Accepted by the operator; mitigated by many successful pipeline converges and by `tailscale`'s role skipping the join on an already-joined host.
- **A drop-in that fails validation stops the converge** before reloading `sshd`, leaving the running daemon unchanged — the safe failure.
- **`ufw show added` parsing** depends on that command's output form; the Molecule scenario adds a stray rule and asserts it is removed, so a change in format fails the test, not the host.
- **The tailnet requirement's text is also edited by PR #328.** This delta starts from #328's wording ("every host this repository configures"), so the two agree; whichever archives second carries the other's text.

## Migration Plan

Merge → both stacks' Terraform apply removes the public SSH rule; the converge removes UFW's `/24` rule and installs the drop-in. Rollback is a pull request restoring `ssh_allowed_cidrs` and `hardening_ssh_allowed_cidrs`.

## Open Questions

None.

## Left as they stand

- *A Host-Scoped Variable Lives in the Host's Own Vars File* (`openspec/specs/iac-host-configuration/spec.md`) lists `hardening_ssh_allowed_cidrs` among variables misplaced in an environment's `group_vars`. This change fixes its value at empty, which makes the misplacement harmless rather than resolving it; where it lives stays with `put-the-remaining-host-scoped-variables-on-the-host-axis`, and task 5.4 records on that entry that a move carries this change's requirement wording with it.
