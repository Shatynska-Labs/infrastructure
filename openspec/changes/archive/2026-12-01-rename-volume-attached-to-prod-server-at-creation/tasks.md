## 1. Plan

- [x] 1.1 Review the artifact set with `ai-toolkit:change-plan-reviewer`, fix until the verdict permits proceeding, and commit the plan. Round 1: CONDITIONALLY APPROVED (1 MINOR: the proposal's "every citation" omitted the backlog entry), applied without a further round.
- [x] 1.2 Before the work pull request, regenerate the `MODIFIED` and `ADDED` blocks from `origin/main`'s `openspec/specs/iac-data-volumes/spec.md` and confirm they match the committed delta. Record the result here. Done 2026-11-30 against `origin/main` at 2606f60 (the branch base; trunk had not moved): regenerating both blocks from its `openspec/specs/iac-data-volumes/spec.md` reproduced the committed delta.
- [x] 1.3 Have `ai-toolkit:change-test-writer` derive tests from the delta under the `.github/tests` row. Read `test-plan.md` and dispose of each **Missing shared arrangement** entry before review. Derived: `.github/tests/test_the_volume_requirement_reads_as_wide_as_it_is.py` (13 tests, 4 failing before implementation by design; the 1979 existing tests stayed green). Every **Missing shared arrangement** entry is kept local, recorded in `test-plan.md`.

## 2. Sweep the retired name

- [x] 2.1 Replace *Volume Attached to Prod Server at Creation* with *Volume Attached to Its Server at Creation* in `.github/tests/test_basis_api_durable_store.py` (module docstring and the `TestProductionVolumeSurvivesTheServerToggle` docstring), `terraform/modules/volume/tests/creation.tftest.hcl` and `terraform/modules/volume/tests/location.tftest.hcl`. Only which name a citation gives changes; no assertion moves. Verify with task 3.2. Done; the four derived citation tests pass.

## 3. Verify

- [x] 3.1 `openspec validate --all` and `openspec validate --archived` pass. `--all`: 11 passed; `--archived`: 80 passed.
- [x] 3.2 Run the retired-names reader over the tracked tree, by importing it with `sys.path` set to `.github/tests`:
  - Import `retired_name_offences`, `decoded` and `_live_names` from `test_the_retired_requirement_names_are_gone`, and `tracked_files` from `test_ci_configuration`.
  - Pass `names=` the old name.
  - Pass `live=` the live names plus the new name.
  - The only offence allowed is in `docs/backlog/rename-volume-attached-to-prod-server-at-creation.md`. Record the output here. Output: 1 offence, `docs/backlog/rename-volume-attached-to-prod-server-at-creation.md:9`, the allowed one.
- [x] 3.3 `python3 -m unittest discover --start-directory .github/tests` from the repository root passes. 1992 tests, OK.
- [x] 3.4 `terraform test` from `terraform/modules/volume` passes. If it cannot run here, record it as not run and why. 17 passed, 0 failed.
- [x] 3.5 `pre-commit run --all-files` exits 0. Exit 0.
- [x] 3.6 Commit, then review the committed diff with `ai-toolkit:change-code-reviewer`. Round 1: APPROVED, no findings.

## 4. Ship

- [x] 4.1 Open the work pull request. Both stacks' plans should show no change, since nothing under `terraform/` changes except module test files. Done: PR #344. Both plan comments read "No changes", and every check passed (Molecule skipped, nothing under `ansible/` changed).
- [x] 4.2 The operator merges and confirms the deploy is healthy. Expected: Terraform Apply is a no-op or does not run, and neither Host Converge nor Platform Deploy runs, since nothing under `ansible/` or `platform/` changes. Done: PR #344 merged 2026-12-01 07:14:00Z as `1c52f16`. Terraform Apply run 46596689433: "No changes" and 0 added / 0 changed / 0 destroyed for both stacks; Host Converge and Platform Deploy did not run. The operator confirmed the deploy healthy.
- [x] 4.3 Confirm the effect. It is a static observation: on `main` after the merge, task 3.2's reader reports the old name only in this change's backlog entry. If the operator judges that a static read does not observe an effect, the gate is waivable as the no-observable-effect class, and the waiver is recorded here. Done: on `1c52f16`, task 3.2's reader reported one offence, `docs/backlog/rename-volume-attached-to-prod-server-at-creation.md:9`, the allowed one; the derived module passes. The operator confirmed on the strength of this static read; no waiver taken.
- [x] 4.4 Archive:
  - Bring the branch to the freshly fetched trunk, run `openspec archive`, then `git add -A`.
  - Delete the backlog entry `rename-volume-attached-to-prod-server-at-creation`, and update `sweep-the-stale-scenario-titles-and-check-them`'s `design_with`.
  - Rerun the full `.github/tests` suite.
  - Open the record pull request.
