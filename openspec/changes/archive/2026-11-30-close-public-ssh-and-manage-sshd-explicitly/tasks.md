Verification commands referenced below, from this project's conventions:

- `terraform test`, from `terraform/modules/server`
- `ansible/scripts/run-molecule test -s <scenario>` for each of `hardening`'s scenarios, from `ansible/roles/hardening` (individually: `--all` is unrunnable on this workstation; CI runs `--all`), reading each by `verify: Executed: Successful`
- `python3 -m unittest discover --start-directory .github/tests`, from the repository root
- `pre-commit run --all-files`
- `openspec validate --all`

## 1. Plan

- [x] 1.1 Plan review by `ai-toolkit:change-plan-reviewer` reaches a verdict that permits proceeding, and any conditions are applied.
- [x] 1.2 Commit the approved plan.
- [x] 1.3 Derive tests from the deltas with `ai-toolkit:change-test-writer`, dispatched with all three rows of `AGENTS.md`'s *Testing* (Terraform module, Molecule for `hardening`, `.github/tests`), and commit them.

## 2. Terraform

- [x] 2.1 In `terraform/modules/server/variables.tf`, remove the non-empty validation on `ssh_allowed_cidrs` and correct its description; keep the `0.0.0.0/0`/`::/0` validation (design.md Decision 1).
- [x] 2.2 In `terraform/modules/server/main.tf`, make the inbound TCP/22 rule a `dynamic "rule"` emitted only when `ssh_allowed_cidrs` is non-empty.
- [x] 2.3 Remove the obsolete `plan_rejects_empty_ssh_allowed_cidrs` run from `tests/validations.tftest.hcl` and record its disposition in `test-plan.md`.
- [x] 2.4 Set `ssh_allowed_cidrs = []` in both stacks' `terraform.tfvars`, with a comment pointing at the bootstrap procedure.
- [x] 2.5 Correct `tests/firewall.tftest.hcl`'s header and rename `plan_ssh_rule_is_always_present` (e.g. `plan_ssh_rule_scoped_to_a_non_empty_list`), keeping its assertion — it is the only test that a non-empty list yields a 22/tcp rule scoped exactly to it; record the rename in `test-plan.md`.

## 3. Ansible

- [x] 3.1 In `hardening`, extend the first assertion to reject a non-canonical `hardening_ssh_allowed_cidrs` entry, and reconcile UFW's 22/tcp allow rules (sourced, source-less, protocol-less or profile) — remove each whose source is neither in the list nor `100.64.0.0/10`, after the tailnet rule is added and before `Enable UFW`; correct the tailnet task's "additive to the public-interface SSH rule" comment (Decision 2).
- [x] 3.2 In `hardening`, ensure `openssh-server` (after `Ensure UFW is installed`, apt-bounded by `hardening_apt_cache_valid_time`), install `/etc/ssh/sshd_config.d/00-hardening.conf` validated with `sshd -t`, add a handler reloading `ssh`, flush handlers, and assert the four effective values from `sshd -T` (Decision 5).
- [x] 3.3 Set `hardening_ssh_allowed_cidrs: []` in `group_vars/staging.yml` and `group_vars/production.yml`, and rewrite their mirror comments to state the steady-state mirror and the bootstrap exception (Decision 3).
- [x] 3.4 Update `hardening`'s README (variables, reconciliation, `sshd`) and `tailscale`'s README opening paragraph.
- [x] 3.5 Correct `.github/workflows/host-converge.yml`'s comment that the cloud firewall admits the operator's range and nothing else.

## 4. Documentation

- [x] 4.1 `docs/bootstrap-a-new-host.md`: §1.3's `ssh_allowed_cidrs` row, §6.1's row, §6.3's command (the run-time range, and what omitting it costs), §6.3a's reachability paragraph and rescue-mode recovery, §6.4's ad-hoc `ansible` commands (tailnet address once the window closes), the closing pull request after §6.6, Appendix B, Appendix C's row.
- [x] 4.2 `docs/runbook-rebuild.md`: the widening in phase 4's pull request and phase 4's "net change is zero" sentence, a widening pull request of its own on the replace route that enters at phase 5, the run-time range in phase 7 and what omitting it costs, the closing pull request after phase 8, and recovery.
- [x] 4.3 `docs/naming-conventions.md`: the paragraph calling the public address the fallback.
- [x] 4.4 Deal with every entry under **Missing shared arrangement** in `test-plan.md` (the project records none, so each is kept with that reason).

## 5. Verify and ship

- [x] 5.1 Run the verification commands above; all pass.
- [x] 5.2 Commit the implementation and have `ai-toolkit:change-code-reviewer` review the committed diff; apply fixes.
- [x] 5.2a Fix: the post-merge converge of PR #335 (runs 46463878791 and 46463921320) failed on both hosts at *Assert sshd's effective authentication settings*, expecting `permitrootlogin without-password`. The hosts' OpenSSH 10.2p1 prints that value as `prohibit-password`; only the Molecule image's OpenSSH 8.9 prints the alias. sshd was configured as intended — `00-hardening.conf` is the only drop-in, and `sshd_config` sets no `PermitRootLogin` above its `Include` (read on both hosts 2026-11-30). Accept either name in the role's assertion, in `sshd-key-only`'s `verify.yml` and in this delta's scenario; re-verify, have the fix reviewed, and ship it as its own pull request. Shipped as PR #340, merged 2026-11-30 as `c07ca21`; its converge, run 46484121061, is green on both stacks (`failed=0`, `changed=0`), with `permitrootlogin` passing the effective-configuration assertion on both hosts.
- [x] 5.3 Open the pull request. After the operator confirms the merge, both applies and both converges, confirm the effect with the operator: from a workstation inside the former `/24` but off the tailnet, `ssh root@<public ipv4>` times out on both hosts; `ssh shatynska-main-production` and `ssh shatynska-main-staging` succeed over the tailnet; `ufw status` on each host lists 22/tcp only from `100.64.0.0/10`; `sshd -T` on each reports the four values; the next pipeline converge reports `changed=0` for the new tasks. Confirmed by the operator on 2026-11-30, on these observations made that day after PR #340's converge (run 46484121061, `c07ca21`): `ssh root@` each host's public IPv4 (staging `2.29.17.183`, production `2.29.14.98`, read from each host's `eth0`) timed out from this workstation over its public route (not the tailnet), while 443 answered on both; `ssh shatynska-main-staging` and `ssh shatynska-main-production` succeeded over the tailnet; the converge's *Read UFW's added rules* listed, on both hosts, 22/tcp only from `100.64.0.0/10` (with 80, 443, and 3000 from `100.64.0.0/10`); its effective-configuration assertion passed all four `sshd -T` values on both hosts; and the run reported `changed=0` on both. Whether this workstation's public address lies inside the former `/24` was not established.
- [x] 5.4 Archive the change on a freshly fetched trunk: re-read PR #328's state first, and if `rename-the-requirements-that-read-narrower-than-they-are` archived *Host Joins a Private Tailnet for Non-Operator SSH Access* in the meantime, rebase this delta's text onto the archived one (or record in #328's change that it must rebase onto this). Delete the `close-public-ssh-and-manage-sshd-explicitly` backlog entry, add to `put-the-remaining-host-scoped-variables-on-the-host-axis` that moving `hardening_ssh_allowed_cidrs` must carry *Public SSH Is Closed Outside a Host's Bootstrap*'s wording with it, sweep `docs/backlog/` for other entries this change touches, and open its record pull request. PR #328 is merged and `rename-the-requirements-that-read-narrower-than-they-are` is archived (PR #339). It MODIFIED *Host Joins a Private Tailnet for Non-Operator SSH Access* only to widen "the prod host" to every configured host, which this delta's text already says; *The Address a Converge Connects To Is Selected Per Run* and *Default-Deny Network Baseline* are unchanged on trunk since this delta was written. So no rebase of the delta was needed. Backlog: deleted `close-public-ssh-and-manage-sshd-explicitly`; added the note to `put-the-remaining-host-scoped-variables-on-the-host-axis`; removed this change from `notice-a-pending-reboot-and-decide-what-does-it`'s `design_with`; `say-what-the-host-firewall-actually-gates` read and unaffected (container-published ports, not 22).
