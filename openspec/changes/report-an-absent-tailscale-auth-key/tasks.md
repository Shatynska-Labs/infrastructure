Two steps this change owes are not in this list, because they happen after the commit that writes this file and so could never be ticked in it: removing the branch and removing the working tree, locally and on the remote, once the record's own pull request has merged and every other pull request this change opened has merged. The archive step itself is task 6.4 below and is unaffected.

## 1. Derived tests

Written by an author other than whoever implements sections 2–3, from this change's delta spec, before implementation. Two rows of `AGENTS.md`'s testing table apply: Molecule (`ansible/scripts/run-molecule test --all` from `ansible/roles/tailscale`, glob `ansible/roles/tailscale/molecule/<scenario>/`) for what the role does, and `.github/tests` (`python3 -m unittest discover --start-directory .github/tests`, glob `.github/tests/*.py`) for the shared condition no container can exercise. Shared test arrangement: none, so every piece of arrangement is declared in the test files and listed in `test-plan.md`.

Fixed here rather than left to the author, because both authors must agree and the spec does not name them: the fact name `tailscale_join_required`, the scenario names `absent-auth-key` and `empty-auth-key`, and that the diagnostic is an `ansible.builtin.assert` (design.md Decisions 1, 3, 4).

- [ ] 1.1 Add `ansible/roles/tailscale/molecule/absent-auth-key/`: converge the role with `tailscale_auth_key` undefined, recording the outcome as `hardening/absent-ssh-cidrs` does; verify the run failed, at an `assert` action, with a message naming `tailscale_auth_key` and containing `-e tailscale_auth_key`, and that the recorded result is not the `censored` one. Use the pinned image, the namespaced instance name and an explicit short `hostname`, as every scenario carries, and a `test_sequence` with no `idempotence`.
- [ ] 1.2 Add `ansible/roles/tailscale/molecule/empty-auth-key/`, converging twice in one run, each attempt in its own `block`/`rescue` recording its own outcome: once with `tailscale_auth_key: ''` and once with a whitespace-only value. Verify the same things of each recorded outcome (design.md Decision 4).
- [ ] 1.3 Add a `.github/tests` module asserting, over `ansible/roles/tailscale/tasks/main.yml`: the task invoking `tailscale up` and the task asserting on `tailscale_auth_key` each have a `when:` that is exactly `tailscale_join_required`; that fact is set by exactly one task, after the task registering `tailscale_status_check` and before both; and no task before the assert references `tailscale_auth_key`. Verify each assertion fails against a copy with the expression duplicated onto the join, one with the assert after the join, and one with the fact set twice.
- [ ] 1.4 Confirm `ansible-verify`'s role selection picks `tailscale` for a diff confined to `ansible/roles/tailscale/`, by running `ansible/scripts/select_molecule_roles.py` against those paths, and that no exclusion of paths established as unread by any scenario covers `ansible/roles/tailscale/`. Record the outcome in `test-plan.md`; read-only — any edit it calls for is task 2.4.
- [ ] 1.5 Run both scenarios and the static suite and confirm each fails for the reason the implementation has not yet supplied. Commit the derived tests and `test-plan.md`, tests only.

## 2. The role

- [ ] 2.1 In `ansible/roles/tailscale/tasks/main.yml`, add a `set_fact` of `tailscale_join_required` immediately after *Check current tailnet connection status*, carrying the existing four-limb expression and its ordering and `POLARITY` comments verbatim; reduce *Bring the host onto the tailnet*'s `when:` to the fact. Verify by 1.3.
- [ ] 2.2 Immediately before the join, add an `assert` under `when: tailscale_join_required` that `tailscale_auth_key` is defined, a string, and non-blank after trimming, with the message design.md Decision 3 specifies; no `no_log`, and nothing interpolated from the key. Verify by 1.1–1.3.
- [ ] 2.3 Correct the comments that say the role has no Molecule scenario (the apt-staleness reason 3 and the hostname pin's "stands in for the Molecule scenario"), and the role's README variable row and `defaults/main.yml` to say an absent or blank key is reported by name when the host must join.
- [ ] 2.4 Where task 1.4 recorded that the role selection, an unread-path exclusion or a permitted read does not cover `ansible/roles/tailscale/`, correct it; otherwise record that none was needed.

## 3. Documentation

- [ ] 3.1 In `docs/bootstrap-a-new-host.md`, the auth-key row: omitting the key now fails at a named check inside `tailscale`. In §6.3a: a censored failure of *Bring the host onto the tailnet* now means the key was supplied and rejected, since an absent or blank one stops at the named check first.
- [ ] 3.2 In `.github/workflows/host-converge.yml`, correct the comment on the empty key: its residual path now fails at the named diagnostic rather than the censored join. Comment only.

## 4. Verification

- [ ] 4.1 Provision the working tree (`ansible-galaxy role install -r ansible/requirements.yml -p ansible/roles`) and run `pre-commit run --all-files`; confirm clean.
- [ ] 4.2 Run `python3 -m unittest discover --start-directory .github/tests`; confirm it passes.
- [ ] 4.3 From `ansible/roles/tailscale`, run each scenario with `ansible/scripts/run-molecule test -s <name>`; confirm exit 0 and `verify: Executed: Successful` for each. Then `destroy --all`.
- [ ] 4.4 Run `openspec validate report-an-absent-tailscale-auth-key --strict`; confirm it passes.
- [ ] 4.5 Commit, dispatch the change's code review over the committed diff, and record the verdict; fix and re-review within three rounds until it clears.

## 5. Ship

- [ ] 5.1 Open the pull request; wait for the operator's confirmation that CI passed (including `molecule (tailscale)` with both scenarios), that it merged, and that the post-merge host converge is healthy on every stack.
- [ ] 5.2 Read the post-merge converge's log: on every host, the new assert and *Bring the host onto the tailnet* both `skipping`. Report any other outcome rather than proceeding.

## 6. Confirm and archive

- [ ] 6.1 Confirm the effect with the operator: in the merged PR's `ansible-verify` run, both `tailscale` scenarios show `verify: Executed: Successful`, and the recorded failure is the named diagnostic. That is the only place the failure path can be provoked without a host off the tailnet.
- [ ] 6.2 Bring the branch back to the freshly fetched trunk.
- [ ] 6.3 Sweep `docs/backlog/`: delete `report-an-absent-tailscale-auth-key`; update any entry naming the `tailscale` role's lack of a scenario.
- [ ] 6.4 Archive the change, stage the move (`git add -A`), commit the record with the backlog sweep, and open its own pull request.
