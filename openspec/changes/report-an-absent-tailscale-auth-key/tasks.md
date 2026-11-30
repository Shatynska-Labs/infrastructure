Two steps this change owes are not in this list, because they happen after the commit that writes this file and so could never be ticked in it: removing the branch and removing the working tree, locally and on the remote, once the record's own pull request has merged and every other pull request this change opened has merged. The archive step itself is task 6.4 below and is unaffected.

## 1. Derived tests

Written by an author other than whoever implements sections 2–3, from this change's delta spec, before implementation. Two rows of `AGENTS.md`'s testing table apply: Molecule (`ansible/scripts/run-molecule test --all` from `ansible/roles/tailscale`, glob `ansible/roles/tailscale/molecule/<scenario>/`) for what the role does, and `.github/tests` (`python3 -m unittest discover --start-directory .github/tests`, glob `.github/tests/*.py`) for the shared condition no container can exercise. Shared test arrangement: none, so every piece of arrangement is declared in the test files and listed in `test-plan.md`.

Fixed here rather than left to the author, because both authors must agree and the spec does not name them: the fact name `tailscale_join_required`, the scenario names `absent-auth-key` and `empty-auth-key`, and that the diagnostic is an `ansible.builtin.assert` (design.md Decisions 1, 3, 4).

- [x] 1.1 Add `ansible/roles/tailscale/molecule/absent-auth-key/`: converge the role with `tailscale_auth_key` undefined, recording the outcome as `hardening/absent-ssh-cidrs` does; verify the run failed, at an `assert` action, with a message naming `tailscale_auth_key` and containing `-e tailscale_auth_key`, and that the recorded result is not the `censored` one. Use the pinned image, the namespaced instance name and an explicit short `hostname`, as every scenario carries, and a `test_sequence` with no `idempotence`.
- [x] 1.2 Add `ansible/roles/tailscale/molecule/empty-auth-key/`, converging twice in one run, each attempt in its own `block`/`rescue` recording its own outcome: once with `tailscale_auth_key: ''` and once with a whitespace-only value. Verify the same things of each recorded outcome (design.md Decision 4). Written with a third attempt, the key unsupplied, ahead of the two, so that "the same diagnostic" is compared inside one container; see `test-plan.md`.
- [x] 1.3 Add a `.github/tests` module asserting, over `ansible/roles/tailscale/tasks/main.yml`: the task invoking `tailscale up` and the task asserting on `tailscale_auth_key` each have a `when:` that is exactly `tailscale_join_required`; that fact is set by exactly one task, after the task registering `tailscale_status_check` and before both; and no task before the assert references `tailscale_auth_key`. Verify each assertion fails against a copy with the expression duplicated onto the join, one with the assert after the join, and one with the fact set twice.
- [x] 1.4 Confirm `ansible-verify`'s role selection picks `tailscale` for a diff confined to `ansible/roles/tailscale/`, by running `ansible/scripts/select_molecule_roles.py` against those paths, and that no exclusion of paths established as unread by any scenario covers `ansible/roles/tailscale/`. Record the outcome in `test-plan.md`; read-only — any edit it calls for is task 2.4. Selector returns `["tailscale"]` for every path under the role, recorded in `test-plan.md`.
- [x] 1.5 Run both scenarios and the static suite and confirm each fails for the reason the implementation has not yet supplied. Commit the derived tests and `test-plan.md`, tests only. Red at authoring for the expected reasons (`test-plan.md`, Baseline); committed as `e8d7c8f`.

## 2. The role

- [x] 2.1 In `ansible/roles/tailscale/tasks/main.yml`, add a `set_fact` of `tailscale_join_required` immediately after *Check current tailnet connection status*, carrying the existing four-limb expression and its ordering and `POLARITY` comments verbatim; reduce *Bring the host onto the tailnet*'s `when:` to the fact. Verify by 1.3.
- [x] 2.2 Immediately before the join, add an `assert` under `when: tailscale_join_required` that `tailscale_auth_key` is defined, a string, and non-blank after trimming, with the message design.md Decision 3 specifies; no `no_log`, and nothing interpolated from the key. Verify by 1.1–1.3. Probed separately for the case no scenario reaches: with `tailscale_status_check.stdout` reading `Running` and the key `''`, the fact is the boolean `False` and both the assert and the join report `skipping` (ansible-core 2.21.3).
- [x] 2.3 Correct the comments that say the role has no Molecule scenario (the apt-staleness reason 3 and the hostname pin's "stands in for the Molecule scenario"), and the role's README variable row and `defaults/main.yml` to say an absent or blank key is reported by name when the host must join.
- [x] 2.4 Where task 1.4 recorded that the role selection, an unread-path exclusion or a permitted read does not cover `ansible/roles/tailscale/`, correct it; otherwise record that none was needed. None needed: the selector picks `tailscale` (task 1.4), and `ansible-verify.yml`'s path filter matches `ansible/**` and excludes only `ansible/inventory/**`, `ansible/playbooks/**`, `ansible/requirements.txt` and `ansible/.envrc*`, so the role is in the filter.

## 3. Documentation

- [x] 3.1 In `docs/bootstrap-a-new-host.md`, the auth-key row: omitting the key now fails at a named check inside `tailscale`. In §6.3a: a censored failure of *Bring the host onto the tailnet* now means the key was supplied and rejected, since an absent or blank one stops at the named check first.
- [x] 3.2 In `.github/workflows/host-converge.yml`, correct the comment on the empty key: its residual path now fails at the named diagnostic rather than the censored join. Comment only.

## 4. Verification

- [x] 4.1 Provision the working tree (`ansible-galaxy role install -r ansible/requirements.yml -p ansible/roles`) and run `pre-commit run --all-files`; confirm clean. Clean, with the tree provisioned (Galaxy role and `ansible/.envrc`).
- [x] 4.2 Run `python3 -m unittest discover --start-directory .github/tests`; confirm it passes. 1916 tests, OK.
- [x] 4.3 From `ansible/roles/tailscale`, run each scenario with `ansible/scripts/run-molecule test -s <name>`; confirm exit 0 and `verify: Executed: Successful` for each. Then `destroy --all`. `absent-auth-key` and `empty-auth-key` each exit 0 with `verify: Executed: Successful`; `destroy --all` exit 0, no `tailscale` container left.
- [x] 4.4 Run `openspec validate report-an-absent-tailscale-auth-key --strict`; confirm it passes.
- [x] 4.5 Commit, dispatch the change's code review over the committed diff, and record the verdict; fix and re-review within three rounds until it clears. Round 1 over `af31573..99cdb77`: CONDITIONALLY APPROVED, one MINOR (two sentences still calling the join condition a `when:`), applied.

## 5. Ship

- [x] 5.1 Open the pull request (PR #337, opened 2026-11-30); wait for the operator's confirmation that CI passed (including `molecule (tailscale)` with both scenarios), that it merged, and that the post-merge host converge is healthy on every stack.
- [x] 5.2 Read the post-merge converge's log: on every host, the new assert and *Bring the host onto the tailnet* both `skipping`. Report any other outcome rather than proceeding. PR #337 merged 2026-11-30 as `0ecd464`, CI green (`molecule (tailscale)` in run 46461325624 shows `verify: Executed: Successful` for both scenarios). Its own converge, run 46463921320, failed on both stacks in `hardening` before reaching `tailscale`, from a defect `close-public-ssh-and-manage-sshd-explicitly` (PR #335) shipped; fixed by PR #340. The first converge after that fix, run 46484121061 at `c07ca21`, is green on both stacks (`failed=0`, `changed=0`), and on both hosts *Decide whether this run joins the tailnet* is `ok` while the auth-key check and *Bring the host onto the tailnet* are both `skipping`.

## 6. Confirm and archive

- [ ] 6.1 Confirm the effect with the operator: in the merged PR's `ansible-verify` run, both `tailscale` scenarios show `verify: Executed: Successful`, and the recorded failure is the named diagnostic. That is the only place the failure path can be provoked without a host off the tailnet.
- [ ] 6.2 Bring the branch back to the freshly fetched trunk.
- [ ] 6.3 Sweep `docs/backlog/`: delete `report-an-absent-tailscale-auth-key`; update any entry naming the `tailscale` role's lack of a scenario.
- [ ] 6.4 Archive the change, stage the move (`git add -A`), commit the record with the backlog sweep, and open its own pull request.
