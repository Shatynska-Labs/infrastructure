# Test plan: close-public-ssh-and-manage-sshd-explicitly

Derived by `change-test-writer` from this change's delta specs at commit `753dbea` (the approved plan), before any implementation existed. The author has not read the implementation of `hardening`, of `terraform/modules/server`, or the committed `group_vars`/`terraform.tfvars` values; every test traces to the delta specs, with `design.md` and `tasks.md` cited where an assertion is derived rather than specified.

This file is not an artifact the OpenSpec schema defines: `openspec instructions apply` will not list it, so read it on purpose before implementing.

## Tests written

All new files; no existing test file was edited, deleted or disabled.

| Suite | File | Run from | Select one |
|---|---|---|---|
| Terraform | `terraform/modules/server/tests/empty_ssh_allowed_cidrs.tftest.hcl` | `terraform/modules/server` | `terraform test -filter=tests/empty_ssh_allowed_cidrs.tftest.hcl` (Terraform selects by file; each run is named below) |
| Molecule | `ansible/roles/hardening/molecule/sshd-key-only/` | `ansible/roles/hardening` | `ansible/scripts/run-molecule test -s sshd-key-only` |
| Molecule | `ansible/roles/hardening/molecule/reconcile-public-ssh-rules/` | `ansible/roles/hardening` | `ansible/scripts/run-molecule test -s reconcile-public-ssh-rules` |
| Molecule | `ansible/roles/hardening/molecule/inert-sshd-drop-in/` | `ansible/roles/hardening` | `ansible/scripts/run-molecule test -s inert-sshd-drop-in` |
| Molecule | `ansible/roles/hardening/molecule/non-canonical-ssh-cidr/` | `ansible/roles/hardening` | `ansible/scripts/run-molecule test -s non-canonical-ssh-cidr` |
| Static | `.github/tests/test_public_ssh_is_closed_and_sshd_is_managed.py` | repository root | `python3 -m unittest discover --start-directory .github/tests -p test_public_ssh_is_closed_and_sshd_is_managed.py`, or a single test as `python3 -m unittest test_public_ssh_is_closed_and_sshd_is_managed.<Class>.<test>` with `.github/tests` on `PYTHONPATH` |

Read each Molecule scenario by `verify: Executed: Successful` in DETAILS (and, for `sshd-key-only` and `reconcile-public-ssh-rules`, `idempotence` having run), not by the recap's `failed=` count.

## Tests per task

| Task | Must go from failing to passing |
|---|---|
| 2.1, 2.2 | `empty_ssh_allowed_cidrs.tftest.hcl`: `plan_accepts_an_empty_ssh_allowed_cidrs_and_emits_no_ssh_rule`, `plan_empty_ssh_allowed_cidrs_leaves_the_web_rules_alone`; and must stay passing: `plan_a_non_empty_ssh_allowed_cidrs_still_yields_one_scoped_ssh_rule`, `plan_still_rejects_ssh_open_to_all_ipv6_alongside_a_real_cidr` (skipped today only because `terraform test` skips the runs after a failed one) |
| 2.3, 2.5 | the obsolete list below |
| 3.1 | Molecule `reconcile-public-ssh-rules`, `non-canonical-ssh-cidr`; and the UFW half of `sshd-key-only` |
| 3.2 | Molecule `sshd-key-only`, `inert-sshd-drop-in`; static `TestTheDropInIsValidatedBeforeItIsInstalled.test_every_drop_in_task_carries_sshds_validation`, `TestTheReloadIsFlushedBeforeTheEffectiveConfigurationIsRead.test_the_drop_in_notifies_and_is_flushed_before_sshd_t` |
| 3.3 | static `TestTheEnvironmentWideUfwListIsNeverWidened.test_every_environments_list_is_empty` |
| 2.4, 3.4, 3.5, 4.x | none: no scenario makes them testable (2.4 is deliberately untested, below) |

The existing `default` and `absent-ssh-cidrs` scenarios must stay green (see *Existing tests that bear on this change*).

## Scenario accounting

23 `#### Scenario:` blocks in the delta specs; 15 covered, 8 uncovered; 15 + 8 = 23.

### iac-host-configuration — MODIFIED *Host Joins a Private Tailnet for Non-Operator SSH Access*

1. **Host is reachable over the tailnet** — UNCOVERED. Text unchanged by this delta; observing it needs a real tailnet and auth key, which no suite here can reach, and the `tailscale` role is outside the dispatched glob.
2. **Public-interface SSH restriction is unaffected** — COVERED. `sshd-key-only` verify task "Assert SSH is admitted from the tailnet range and from nowhere else" (the "none when that list is empty" arm); `reconcile-public-ssh-rules` verify task "Assert SSH is admitted from exactly the configured range and the tailnet" (the "exactly the sources … and no others" arm).
3. **Tailnet SSH does not depend on public SSH sources** — COVERED. `sshd-key-only` verify task "Assert SSH is admitted from the tailnet range and from nowhere else" (list `[]`; tailnet rule present; no `Anywhere` source).
4. **Tailscale auth key is never committed** — UNCOVERED. Text unchanged; no behaviour in this change bears on it; the repository's secret scanning is the existing mechanism and was not re-derived.

### iac-host-configuration — MODIFIED *The Address a Converge Connects To Is Selected Per Run*

5. **A run supplying no selection reaches the public address** — UNCOVERED.
6. **A run selecting the tailnet address reaches the host over the tailnet** — UNCOVERED.
7. **An unrecognised selection fails the run** — UNCOVERED.
8. **The selection adds no reachable host and removes no guard** — UNCOVERED.

Reason for 5–8: the delta changes only the requirement's rationale paragraph; all four scenarios are verbatim the current ones. They describe what a run connects to, which the change that introduced them recorded as manual verification; the static shape tests in `.github/tests/test_host_converge_workflow.py` (`TestTheConnectionAddressIsSelectableAndDefaultsToThePublicOne`, `TestTheConvergeSelectsTheAddressTheInventoryReads`) bear on them and are not superseded.

### iac-host-configuration — ADDED *Public SSH Is Closed Outside a Host's Bootstrap*

9. **The environment-wide UFW list is never widened** — COVERED. `test_public_ssh_is_closed_and_sshd_is_managed.TestTheEnvironmentWideUfwListIsNeverWidened.test_every_environments_list_is_empty`; discriminators in `TestTheWidenedListCheckDiscriminates` (5 tests).
10. **A bootstrap's closing pull request empties the cloud firewall list** — DELIBERATELY UNTESTED. The scenario itself says it is enforced by procedure, not a static check (design.md Decision 3): a widened `ssh_allowed_cidrs` on the trunk is correct during a bootstrap and indistinguishable from one left open. No test reads any `terraform.tfvars`.
11. **A non-canonical source is refused before the host changes** — COVERED. Molecule `non-canonical-ssh-cidr` (verify tasks "Assert the run failed …", "Assert the failure names the offending entry", "Assert the host was not changed before the run stopped").
12. **A stale public SSH rule is removed by a converge** — COVERED. Molecule `reconcile-public-ssh-rules` verify task "Assert SSH is admitted from exactly the configured range and the tailnet".
13. **A bootstrap converge admits the operator's range for that run** — COVERED, partially. `reconcile-public-ssh-rules` verify tasks "Assert UFW is enabled …" and "Assert SSH is admitted from exactly the configured range and the tailnet". What is observed is that the range's rule is present with UFW enabled after the converge; "the run is not cut off" itself is not observable in Molecule, which reaches the instance through `docker exec`, not SSH.
14. **The next pipeline converge closes the bootstrap's rule** — COVERED. `reconcile-public-ssh-rules` verify task "Assert the bootstrap's range is closed and the tailnet still admitted" (second role run with `[]`).

### iac-host-configuration — ADDED *The SSH Daemon's Authentication Settings Are Managed Explicitly*

15. **The effective configuration is key-only** — COVERED. `sshd-key-only` verify task "Assert the effective configuration is key-only".
16. **An image default allowing passwords is overridden** — COVERED. Same task, against prepare.yml's planted `/etc/ssh/sshd_config.d/50-cloud-init.conf`.
17. **An inert drop-in fails the converge** — COVERED. Molecule `inert-sshd-drop-in`.
18. **The drop-in is validated before it is installed** — COVERED. `TestTheDropInIsValidatedBeforeItIsInstalled.test_every_drop_in_task_carries_sshds_validation`; discriminators in `TestTheDropInChecksDiscriminate`.
19. **The running daemon carries the asserted configuration** — COVERED. Ordering: `TestTheReloadIsFlushedBeforeTheEffectiveConfigurationIsRead.test_the_drop_in_notifies_and_is_flushed_before_sshd_t`. Effect: `sshd-key-only` verify task "Assert the running daemon offers neither password method", against prepare.yml's probe showing password offered before the role ran.
20. **A second converge changes nothing** — COVERED. The `idempotence` action of Molecule `sshd-key-only` (default sequence), which fails on any `changed` task including a reload handler.

### iac-safety-hardening — MODIFIED *Default-Deny Network Baseline*

21. **Prod server is not reachable on unspecified ports** — UNCOVERED. Text unchanged; observing it needs a live server. The existing plan-level firewall tests bear on it and are unaffected.
22. **SSH exposure is explicitly scoped** — COVERED. `empty_ssh_allowed_cidrs.tftest.hcl` runs `plan_a_non_empty_ssh_allowed_cidrs_still_yields_one_scoped_ssh_rule` and `plan_still_rejects_ssh_open_to_all_ipv6_alongside_a_real_cidr`; the existing `validations.tftest.hcl` runs `plan_rejects_ssh_open_to_all_ipv4`, `plan_rejects_ssh_open_to_all_ipv6`, `plan_rejects_ssh_open_to_all_ipv4_even_alongside_a_real_cidr` continue to bear.
23. **No SSH sources produce no SSH rule** — COVERED. `plan_accepts_an_empty_ssh_allowed_cidrs_and_emits_no_ssh_rule`, `plan_empty_ssh_allowed_cidrs_leaves_the_web_rules_alone`.

## Assertion classification

SPECIFIED traces to a delta's SHALL text or scenario; DERIVED to `design.md`/`tasks.md` or this author's judgment. Each file also carries its own annotations.

**Terraform — `empty_ssh_allowed_cidrs.tftest.hcl`**
- `plan_accepts_…`: no inbound port-22 rule — SPECIFIED; zero rules in total with web empty — DERIVED (default-deny enumerates nothing when given nothing); exactly one firewall attached — SPECIFIED (requirement's attachment clause).
- `plan_empty_…_web_rules_alone`: no port-22 rule — SPECIFIED; exactly two rules, 443 rule scoped to web list — DERIVED (the conditional SSH rule must not take the web rules with it).
- `plan_a_non_empty_…`: exactly one port-22 rule, scoped exactly to the list — SPECIFIED ("SSH exposure is explicitly scoped").
- `plan_still_rejects_…ipv6_alongside_a_real_cidr`: SPECIFIED ("SHALL NOT permit SSH from `0.0.0.0/0`"; proposal: the prohibition stays).

**Static — `test_public_ssh_is_closed_and_sshd_is_managed.py`**
- Any group_vars file, `all` included, setting the list to anything but `[]` is reported — SPECIFIED. An environment's group_vars not setting it at all is reported — SPECIFIED ("SHALL be empty"; unset is not empty). Reading the `group_vars/<group>/` directory layout too — DERIVED. Every non-`all` group read as an environment — DERIVED (see project questions).
- Every task writing into `/etc/ssh/sshd_config.d/` carries `validate` invoking `sshd` with `-t` and `%s` — SPECIFIED; at least one such task exists — SPECIFIED (non-vacuity); the directory itself — DERIVED (design.md Decision 5).
- The drop-in task notifies a handler — SPECIFIED ("reloading `sshd` only when they change"); a `meta: flush_handlers` sits after it and before the first `sshd -T` read in the same task file — SPECIFIED in substance ("reloaded before the effective configuration is asserted"), DERIVED in shape (design.md Decision 5; same file, `meta: flush_handlers`).

**Molecule — `sshd-key-only`**
- Four `sshd -T` values — SPECIFIED. Planting all four keywords permissively in the fixture, not only `PasswordAuthentication` — DERIVED (otherwise three of the four pass on defaults).
- Daemon offers `publickey` and neither `password` nor `keyboard-interactive` — SPECIFIED (running daemon carries the configuration); the probe method (client's `Permission denied (…)` list) — DERIVED.
- 22/tcp sources == `[100.64.0.0/10]` with UFW active — SPECIFIED.
- prepare.yml guards (fixture effective; password offered before) — fixture checks, not assertions about the role.

**Molecule — `reconcile-public-ssh-rules`**
- Sources == {list, tailnet} after converge; stale sourced rule removed; listed rule present — SPECIFIED. Recognising source-less, protocol-less and `OpenSSH`-profile rules as SSH rules — DERIVED (design.md Decision 2). `198.51.100.0/24 → 8080/tcp` survives both converges — DERIVED (Decision 2's port-22 scope). Sources == `[tailnet]` after a second run with `[]` — SPECIFIED. The bootstrap range supplied as a play variable rather than `-e` — DERIVED (precedence is Ansible's, not the role's).

**Molecule — `inert-sshd-drop-in`**
- Converge failed — SPECIFIED; message names `passwordauthentication` (case-insensitive, top-level `msg` or a looped item's `msg`) — SPECIFIED; a drop-in setting `PasswordAuthentication no` exists under `sshd_config.d/` — SPECIFIED (the scenario's WHEN). Making the drop-in inert by a `PasswordAuthentication yes` above `sshd_config`'s `Include` — DERIVED.

**Molecule — `non-canonical-ssh-cidr`**
- Run failed — SPECIFIED; message names `176.104.184.7/24` — SPECIFIED; `ufw` not installed — SPECIFIED ("before any task changes the host"), relying on `Ensure UFW is installed` staying the first host-changing task (design.md Decision 5).

**Deliberately untested**: scenario 10 (above). Also not asserted anywhere: the drop-in's file name, mode and owner (design.md Decision 5 states them; no scenario does); that `openssh-server` is installed by the role and bounded by `hardening_apt_cache_valid_time` (design.md Decision 5; the existing `test_apt_index_staleness_bound.py` already sweeps every own-role apt task for a bound, so it will reach the new task).

### Discriminators and red-at-authoring records (static suite)

- `test_every_environments_list_is_empty` — red at authoring on real content: both `production.yml` and `staging.yml` set a non-empty list. Fixture discriminators: `TestTheWidenedListCheckDiscriminates` (sound posture passes; widened env, unset env, widened `all`, directory layout each reported).
- `test_every_drop_in_task_carries_sshds_validation` and `test_the_drop_in_notifies_and_is_flushed_before_sshd_t` — red at authoring only on the existence limb (no drop-in task yet); that establishes the task's absence, not the validation or ordering limbs. Those limbs are discriminated by `TestTheDropInChecksDiscriminate` (sound shape passes; missing `validate`, `visudo`, `sshd -t` without the file, no drop-in, block nesting, missing flush, flush after read, no `notify` each reported).

## Added during implementation

- `ansible/roles/hardening/molecule/reconcile-single-address-and-rule-shapes/` — written by the implementer after `ai-toolkit:change-code-reviewer` found that a `/32` entry was added and then deleted by the reconcile (UFW stores it without the prefix), and that the rule matcher missed ranges and commented rules and mistook a source port for SSH. Traces to *Public SSH Is Closed Outside a Host's Bootstrap*, scenarios "A bootstrap converge admits the operator's range for that run" and "A stale public SSH rule is removed by a converge". Not independently derived, which is why it is listed here. Red against commit `8e48d85` (idempotence failed on the add/delete pair), green after the fix.

## Obsolete-test candidates

Every entry is a **candidate for human confirmation**, not a conclusion. Found by searching the three dispatched globs only (`terraform/modules/server/tests/`, `ansible/roles/hardening/molecule/`, `.github/tests/`) for `ssh_allowed_cidrs`, `hardening_ssh_allowed_cidrs`, port-22 firewall assertions, `sshd`, and the operator range; no earlier `test-plan.md` was supplied.

1. `terraform/modules/server/tests/validations.tftest.hcl`, run `plan_rejects_empty_ssh_allowed_cidrs` (`terraform test -filter=tests/validations.tftest.hcl`). Superseded by: iac-safety-hardening MODIFIED *Default-Deny Network Baseline* ("An empty list of SSH source CIDRs SHALL be accepted … rather than being refused as a lockout"; scenario "No SSH sources produce no SSH rule"). Evidence: the run sets `ssh_allowed_cidrs = []` and `expect_failures = [var.ssh_allowed_cidrs]`. design.md Decision 1 and tasks.md 2.3 name it for removal. It will fail once the validation is removed.
2. `terraform/modules/server/tests/firewall.tftest.hcl`, run `plan_ssh_rule_is_always_present`, and that file's header comment ("SSH is always allowed in"). Superseded by: the same MODIFIED requirement — the SSH rule is now conditional. Evidence: the run's name and the header claim unconditional presence; its assertion (inbound TCP/22 scoped exactly to a non-empty list) still holds under the file's non-empty `ssh_allowed_cidrs`, so this is a rename/comment candidate, not a removal (tasks.md 2.5).

**Dispositions (implementation):**
- Entry 1 — confirmed obsolete and **removed** with the validation it asserted (task 2.3); `empty_ssh_allowed_cidrs.tftest.hcl` asserts the replacement behaviour.
- Entry 2 — confirmed stale in name only; **renamed** to `plan_ssh_rule_scoped_to_a_non_empty_list` and the header corrected, assertion unchanged (task 2.5).

Examined and judged **not** obsolete (recorded so the absence of an entry is distinguishable from not having looked):
- `firewall.tftest.hcl` `plan_no_web_rule_when_web_allowed_cidrs_is_empty` (asserts one rule) — still holds, because the file's variables give a non-empty SSH list; its error message's "should stay SSH-only" is mildly dated prose.
- `ansible/roles/hardening/molecule/default/` — its SSH assertions use a supplied canonical list (`203.0.113.0/24`) and still hold. Its `converge.yml` header ("the variable state this repo actually runs in production today: SSH allowed from a configured CIDR") becomes untrue prose; its apt assertions name the fail2ban install as the "second" bounded apt task, which stays true in effect if the new `openssh-server` install is bounded (design.md Decision 5), though "second" may become inaccurate as a count.
- `ansible/roles/hardening/molecule/absent-ssh-cidrs/` — still holds; it depends on `Ensure UFW is installed` remaining the first host-changing task, which design.md Decision 5 preserves.
- `.github/tests/test_ci_configuration.py` `TestRequiredRoleInputsAreAssertedBeforeTheRoleActs` (reads `hardening`'s first assertion for its type limbs) — still holds if the canonical-form check extends that assertion (design.md Decision 2); it bears on task 3.1.
- `.github/tests/test_a_deploy_key_is_bound_to_one_host.py` `UNMET_PLACEMENTS` lists `hardening_ssh_allowed_cidrs` — unchanged by design.md *Left as they stand*.

## Unresolved project questions

1. **Which group_vars groups are environments.** The static check treats every `ansible/inventory/group_vars/` group other than `all` as an environment that must set the list to `[]`. True today (`production`, `staging`). A tenant-axis group_vars file added later would be reported as an environment lacking the list — a loud false positive. Depends: `test_every_environments_list_is_empty`.
2. **The role does not rewrite `/etc/ssh/sshd_config`.** `inert-sshd-drop-in` makes the drop-in inert by a line above `sshd_config`'s `Include`. If the implementation also manages `sshd_config`, the fixture is removed, the WHEN no longer holds, and the scenario reports a converge that succeeded. Depends: Molecule `inert-sshd-drop-in`.
3. **Reload-before-assert is in the same task file.** The ordering check looks for `meta: flush_handlers` between the drop-in task and the `sshd -T` read within one file under `ansible/roles/hardening/tasks/`. An implementation splitting them across `include_tasks` files would be reported. Depends: `test_the_drop_in_notifies_and_is_flushed_before_sshd_t`.
4. **`sshd -T` reports `PermitRootLogin prohibit-password` as `without-password`** on the pinned Ubuntu 22.04 image's OpenSSH, as the spec states. Depends: `sshd-key-only`.
   **Disposition (task 5.2a):** true of that image and false of the hosts. OpenSSH 10.2p1 on both hosts prints `prohibit-password`, which failed every post-merge converge. The scenario and the role now accept either name; the image still exercises only `without-password`, so the other spelling is covered by the hosts' own converges and not by Molecule.
5. **Stack skills.** `testing` and `ansible` were loaded (`ansible` after the tests were drafted; nothing in it changed them); the library's `terraform` and `python` skills were not loaded.

## Missing shared arrangement

The project records that no suite has a shared test arrangement (AGENTS.md, *Testing*), and the dispatch named none, so there is no home to propose for any entry. Every entry below is declared locally in the file that uses it.

1. **`ROOT`, `tracked_names()`, `walked_names()`, `_TolerantLoader`/`load_yaml()`** — declared in `.github/tests/test_public_ssh_is_closed_and_sshd_is_managed.py`. Stand in for: the repository root, the tracked-file enumeration (`git ls-files`), a fixture-tree walk, and a YAML loader tolerating `!vault`. Used by: every test in that module. Near-miss: `test_ci_configuration.py` has `ROOT`, `tracked_names()`/`committed_files()`/`tracked_files()` and a YAML loader — a test module, not a shared arrangement, so not imported. Proposed home: none (no shared arrangement); `docs/backlog/`'s `share-the-static-suites-test-arrangement` is where one would come from.
2. **`flatten_tasks()`, `task_module()`, `module_arguments()`** — same file. Stand in for: an Ansible task-file reader. Used by: `TestTheDropInIsValidatedBeforeItIsInstalled`, `TestTheReloadIsFlushedBeforeTheEffectiveConfigurationIsRead`, `TestTheDropInChecksDiscriminate`. Near-miss: `test_apt_index_staleness_bound.py` and `test_ci_configuration.py` carry task readers of their own (test modules). Proposed home: none.
3. **`ssh_rules.py`** — declared twice, identically, in `ansible/roles/hardening/molecule/reconcile-public-ssh-rules/ssh_rules.py` and `ansible/roles/hardening/molecule/sshd-key-only/ssh_rules.py` (neither scenario takes it from the other). Stands in for: a reader of UFW's SSH-admitting rules from `ufw show added`. Used by: `run-molecule test -s reconcile-public-ssh-rules` (prepare + verify) and `run-molecule test -s sshd-key-only` (verify). Near-miss: none. Proposed home: none.
4. **The block/rescue outcome-marker pattern** — declared in `inert-sshd-drop-in/converge.yml` and `non-canonical-ssh-cidr/converge.yml`. Stands in for: a channel from converge to verify. Found in: `ansible/roles/hardening/molecule/absent-ssh-cidrs/converge.yml` (a test module, copied, not imported). Proposed home: none.
5. **The sshd fixtures** — `sshd-key-only/prepare.yml` (planted `50-cloud-init.conf`) and `inert-sshd-drop-in/prepare.yml` (`PasswordAuthentication yes` above the `Include`); **the UFW stale-rule fixture** in `reconcile-public-ssh-rules/prepare.yml`. Stand in for: an image whose sshd/UFW state the role must override. Near-miss: none. Proposed home: none.

**Disposition, every entry above: kept local.** Reason: this project records no shared test arrangement in any suite (AGENTS.md, *Testing*), so there is nothing to promote into; creating one is `share-the-static-suites-test-arrangement`'s decision, not this change's.

## Baseline

Taken at `753dbea` before any test was written.

- **Terraform** (full, `terraform/modules/server`): 24 passed, 0 failed. Required `terraform init -backend=false` first; the worktree had no provider cache.
- **Static** (full, `.github/tests`): 1836 tests, OK.
- **Molecule** (`hardening`): no baseline taken for the existing `default` and `absent-ssh-cidrs` scenarios. Reason: `--all` exhausts this workstation's memory, and the dispatch asked only for single-scenario runs to confirm the new scenarios are red; CI runs `--all`.

After writing (red-at-authoring record):

- **Terraform**: `empty_ssh_allowed_cidrs.tftest.hcl` — `plan_accepts_an_empty_ssh_allowed_cidrs_and_emits_no_ssh_rule` fails at the module's non-empty validation (the assertions never ran: target-absent, not a wrong value); the other three runs are skipped by `terraform test` after that failure. The other 24 runs are unchanged.
- **Static**: 1853 tests, 3 failures — exactly the three named above; no existing test changed result. Also run in a scratch clone with the new files committed, so tracked-file sweeps (instance-name namespacing, image pin, hostname) read the new scenarios: same 3 failures and nothing else. `ansible-lint` over the four new scenarios: 0 failures.
- **Molecule**: each new scenario run individually with `ansible/scripts/run-molecule test -s <name>`; all four exited non-zero for the intended reason (the code ran and produced the wrong outcome), each failing at `verify` after `converge` succeeded. `non-canonical-ssh-cidr`: verify's first assertion failed because the pre-change role converged with `176.104.184.7/24`. `inert-sshd-drop-in`: the pre-change role converged although `sshd -T` reported `passwordauthentication yes`. A first run failed in this scenario's own prepare (`sshd -T`: "Missing privilege separation directory: /run/sshd", a fixture defect, state 3), so prepare now restarts `ssh` first; the re-run reached verify as described. `sshd-key-only`: prepare, converge and idempotence succeeded; verify failed with all four values still `yes` from the planted drop-in. `reconcile-public-ssh-rules`: prepare, converge and idempotence succeeded; verify failed with SSH admitted from `100.64.0.0/10`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and `Anywhere`, so the parser recognised every stale fixture rule. `docker ps -a` showed no container left in this tree's namespace afterwards.
