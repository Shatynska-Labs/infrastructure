## 1. Plan

- [x] 1.1 Review the artifact set with `ai-toolkit:change-plan-reviewer`, fix until the verdict permits proceeding, and commit the plan. Round 1: CONDITIONALLY APPROVED (1 MINOR: the proposal's "every citation" omitted the backlog entry), applied without a further round.
- [ ] 1.2 Before the work pull request, regenerate the `MODIFIED` and `ADDED` blocks from `origin/main`'s `openspec/specs/iac-data-volumes/spec.md` and confirm they match the committed delta. Record the result here.
- [ ] 1.3 Have `ai-toolkit:change-test-writer` derive tests from the delta under the `.github/tests` row. Read `test-plan.md` and dispose of each **Missing shared arrangement** entry before review.

## 2. Sweep the retired name

- [ ] 2.1 Replace *Volume Attached to Prod Server at Creation* with *Volume Attached to Its Server at Creation* in `.github/tests/test_basis_api_durable_store.py` (module docstring and the `TestProductionVolumeSurvivesTheServerToggle` docstring), `terraform/modules/volume/tests/creation.tftest.hcl` and `terraform/modules/volume/tests/location.tftest.hcl`. Only which name a citation gives changes; no assertion moves. Verify with task 3.2.

## 3. Verify

- [ ] 3.1 `openspec validate --all` and `openspec validate --archived` pass.
- [ ] 3.2 Run the retired-names reader over the tracked tree, by importing it with `sys.path` set to `.github/tests`:
  - Import `retired_name_offences`, `decoded` and `_live_names` from `test_the_retired_requirement_names_are_gone`, and `tracked_files` from `test_ci_configuration`.
  - Pass `names=` the old name.
  - Pass `live=` the live names plus the new name.
  - The only offence allowed is in `docs/backlog/rename-volume-attached-to-prod-server-at-creation.md`. Record the output here.
- [ ] 3.3 `python3 -m unittest discover --start-directory .github/tests` from the repository root passes.
- [ ] 3.4 `terraform test` from `terraform/modules/volume` passes. If it cannot run here, record it as not run and why.
- [ ] 3.5 `pre-commit run --all-files` exits 0.
- [ ] 3.6 Commit, then review the committed diff with `ai-toolkit:change-code-reviewer`.

## 4. Ship

- [ ] 4.1 Open the work pull request. Both stacks' plans should show no change, since nothing under `terraform/` changes except module test files.
- [ ] 4.2 The operator merges and confirms the deploy is healthy. Expected: Terraform Apply is a no-op or does not run, and neither Host Converge nor Platform Deploy runs, since nothing under `ansible/` or `platform/` changes.
- [ ] 4.3 Confirm the effect. It is a static observation: on `main` after the merge, task 3.2's reader reports the old name only in this change's backlog entry. If the operator judges that a static read does not observe an effect, the gate is waivable as the no-observable-effect class, and the waiver is recorded here.
- [ ] 4.4 Archive:
  - Bring the branch to the freshly fetched trunk, run `openspec archive`, then `git add -A`.
  - Delete the backlog entry `rename-volume-attached-to-prod-server-at-creation`, and update `sweep-the-stale-scenario-titles-and-check-them`'s `design_with`.
  - Rerun the full `.github/tests` suite.
  - Open the record pull request.
