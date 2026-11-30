# Test plan: rename-volume-attached-to-prod-server-at-creation

Derived by `change-test-writer` from the delta spec committed at e72be5f, before any implementation. This file is not an artifact the OpenSpec schema defines: `openspec instructions apply` does not surface it, and it must be read on purpose.

## What was written

One new module, `.github/tests/test_the_volume_requirement_reads_as_wide_as_it_is.py`, under the `.github/tests` row. No existing test was edited, deleted or disabled, and nothing outside `.github/tests/*.py` was written except this file. Run it alone with:

    cd .github/tests && python3 -m unittest test_the_volume_requirement_reads_as_wide_as_it_is

Every test below is selectable as `test_the_volume_requirement_reads_as_wide_as_it_is.<Class>.<test>` the same way (from `.github/tests`, or with it on `sys.path`).

The Terraform row was not written to: the dispatch named only the `.github/tests` glob, and the requirement's behaviour does not change, only its name.

## What implementation must make pass, per task

| Task | Tests that go from failing to passing |
|---|---|
| 2.1 (`test_basis_api_durable_store.py`, module docstring) | `test_the_volume_requirement_reads_as_wide_as_it_is.TestTheRenamedRequirementIsCitedByItsNewName.test_the_durable_store_module_docstring_cites_the_new_name` |
| 2.1 (`test_basis_api_durable_store.py`, `TestProductionVolumeSurvivesTheServerToggle` docstring) | `test_the_volume_requirement_reads_as_wide_as_it_is.TestTheRenamedRequirementIsCitedByItsNewName.test_the_durable_store_volume_class_docstring_cites_the_new_name` |
| 2.1 (`terraform/modules/volume/tests/creation.tftest.hcl`) | `test_the_volume_requirement_reads_as_wide_as_it_is.TestTheRenamedRequirementIsCitedByItsNewName.test_the_volume_modules_creation_test_cites_the_new_name` |
| 2.1 (`terraform/modules/volume/tests/location.tftest.hcl`) | `test_the_volume_requirement_reads_as_wide_as_it_is.TestTheRenamedRequirementIsCitedByItsNewName.test_the_volume_modules_location_test_cites_the_new_name` |
| 3.3 | the whole suite green, including the four above and the nine discriminators in `TestTheseReadsDiscriminate` (already green) |

The module docstring and the class docstring are read by parsing the file with `ast`, not by a text search of the whole file, so each of the two sites must carry the new name in its own docstring.

## Baseline

**Full baseline, before this module existed:** `python3 -m unittest discover --start-directory .github/tests` from the repository root at e72be5f, clean tree -- 1979 tests, **OK**, no failures, no errors, no skips (44.6 s).

**After adding the module:** 1992 tests, **4 failures, all in this module, 0 errors**; the 1979 pre-existing tests still pass. All four are state 1 in the testing standard's terms, not an absent target: each file was read (a missing file or class raises `CitingFileUnreadable` with a different message) and does not state the new name. The two `.tftest.hcl` files were not opened by this pass (outside its read set); their failures establish that they exist and do not cite the new name, which the proposal's account (they cite the old one) predicts. Red at authoring on real content is the observed failure the testing standard records; the green transition at task 2.1 is the confirmation.

The nine `TestTheseReadsDiscriminate` tests are fixture-driven discriminators and pass at authoring, as they should: they supply their own material and establish that each read can fail.

## Assertion classification

| Test | Classification | Traces to |
|---|---|---|
| `TestTheRenamedRequirementIsCitedByItsNewName.*` (4) | Derived | proposal, What Changes, third bullet ("Replace every citation of the old name in committed files outside `openspec/` ..."); tasks.md 2.1. No scenario names these files. The new name itself is specified (the `ADDED` heading). |
| `TestTheseReadsDiscriminate.*` (9) | Derived (fixture-driven discriminators) | establish that the reads above can fail: a wrapped name is found, an absent name or a same-shaped different name is not, nothing matches across a paragraph break, a class docstring is read from the named class only, a string in a function body is not a docstring citation, a missing class or file fails rather than passing |

**Deliberately untested, with reasons:**

- **That the old name is gone from these four sites, or from anywhere outside `openspec/`.** Not written, following the precedent `rename-the-requirements-that-read-narrower-than-they-are` (its `test-plan.md`, "Deliberately untested"): (1) `test_the_retired_requirement_names_are_gone.py` covers it from the archive commit on, deriving the name from the archived `REMOVED` block; (2) a module naming the old name as a literal becomes an offence against that sweep at archive, which exempts only its own path, so it would turn the record's pull request red; (3) deriving it from the in-flight `REMOVED` block would impose a pre-archive sweep convention design.md does not make; (4) `docs/backlog/rename-volume-attached-to-prod-server-at-creation.md` legitimately carries the old name until the archive deletes it. Consequence: a site citing both names passes these four tests. Task 3.2's recorded run of the retired-names reader is the pre-archive check, and the sweep is the post-archive one.
- **That the main spec, once merged, names the requirement by its new name and that *Conditional Volume Creation* cites it.** That is `openspec archive`'s merge of the delta; asserting it before archive would be red throughout the work pull request. `openspec validate --all` (task 3.1) is the check on the delta itself.
- **The requirement's scenarios** (all nine): see Scenario accounting. The rename changes no behaviour.

## Obsolete-test candidates (for human confirmation; none edited or deleted)

The search was bounded to `.github/tests/*.py` (searched for the old name, including wrapped across lines, and for `iac-data-volumes`); no earlier `test-plan.md` was supplied for this change. The `.tftest.hcl` files the proposal names are outside that glob and were not searched; the proposal already lists them for a comment-only re-point.

| Test | Superseding delta | Evidence | Status |
|---|---|---|---|
| `test_basis_api_durable_store.TestProductionVolumeSurvivesTheServerToggle.test_the_production_volume_survives_its_server_toggle`, `...test_the_production_volume_server_reference_is_null_without_a_server`, `...test_the_production_volume_keeps_its_address`, `...test_the_staging_volume_stays_coupled_to_its_server` | `iac-data-volumes` REMOVED *Volume Attached to Prod Server at Creation* / ADDED *Volume Attached to Its Server at Creation*; MODIFIED *Conditional Volume Creation* (citation only) | The class docstring (line 467-468) traces these tests to the removed requirement by name; the module docstring (lines 14-15) lists it among the requirements traced. Every assertion survives unchanged: the replacement's text and scenarios are byte-identical apart from the name (verified by diffing the delta against `openspec/specs/iac-data-volumes/spec.md`). | Candidate -- provenance re-point only (task 2.1); no assertion is superseded |

No test in the glob was found whose assertion is superseded. That is "none found by this search", not "none exists" -- though the delta's text-identity makes a superseded assertion unlikely anywhere.

## Unresolved project questions

1. **No ruff/mypy available, and AGENTS.md records no linter for `.github/tests`.** The module was read through for the python skill's traps instead (no mutable defaults, no late-binding closures, no broad excepts; `OSError` only is caught). Depends: none functionally.
2. **No stack-specific testing skill for Python `unittest` static reads exists beyond `python`**, which was loaded; nothing else applied. Depends: none.

The shared arrangement is not a question here: AGENTS.md states no suite has one.

## Missing shared arrangement

AGENTS.md states that no suite has a shared test arrangement, so the dispatch named none, and every piece below is declared in `.github/tests/test_the_volume_requirement_reads_as_wide_as_it_is.py` with no home to propose (`docs/backlog/`'s `share-the-static-suites-test-arrangement` is the change that would give the suite one). Nothing was imported from another test module.

**Disposition (apply):** every entry below is **kept** local. AGENTS.md records that no suite has a shared test arrangement, and creating one is a decision about the project's testing strategy, not a step of this change.

| Declared name | Stands in for | Used by | Near-miss in shared arrangement | Found in test module | Proposed home |
|---|---|---|---|---|---|
| `CitingFileUnreadable`, `read_required` | reading a fixed committed file, failing rather than skipping when absent | every test in `TestTheRenamedRequirementIsCitedByItsNewName`; `TestTheseReadsDiscriminate.test_a_missing_file_fails_rather_than_passing` | none (no shared arrangement) | `test_basis_api_durable_store.py` (`read_required`), `test_the_requirements_read_as_wide_as_they_are.py` (`tracked_text`) | none to propose |
| `LEADING_MARKERS`, `BREAK`, `DROPPED`, `normalised`, `states` | reading a phrase across wrapped comment, docstring and string-literal lines | all four `TestTheRenamedRequirementIsCitedByItsNewName` tests; `TestTheseReadsDiscriminate.*` | none | copied in form from `test_the_requirements_read_as_wide_as_they_are.py` (same names) | none to propose |
| `module_and_class_docstrings` | a Python module's own and one class's docstring, by static parse | `TestTheRenamedRequirementIsCitedByItsNewName.test_the_durable_store_module_docstring_cites_the_new_name`, `...test_the_durable_store_volume_class_docstring_cites_the_new_name`; four `TestTheseReadsDiscriminate` tests | none | -- | none to propose |

## Scenario accounting

9 `#### Scenario:` blocks in the one delta spec (`specs/iac-data-volumes/spec.md`); 9 rows below, each accounted for once. The `REMOVED` block carries no scenarios of its own. None is covered by a new test: the rename changes no obligation and no scenario text, so each scenario's behaviour is exactly what it was before, and is covered (or not) where it already was. Existing coverage is named as what still bears on the scenario, not re-derived: the static halves from `test_basis_api_durable_store.py`'s docstrings, which this pass read; the plan-level halves from the dispatch's statement that `terraform/modules/volume/tests/creation.tftest.hcl` and `location.tftest.hcl` cover them, which this pass did not read (outside its glob).

| # | Delta | Scenario | Covered by a new test? | Reason / existing coverage |
|---|---|---|---|---|
| 1 | ADDED *Volume Attached to Its Server at Creation* | Volume is created already attached | Uncovered | Behaviour unchanged by rename; Terraform module tests per dispatch |
| 2 | ADDED | Volume shares the server's location | Uncovered | Unchanged; `test_basis_api_durable_store.TestProductionVolumeSurvivesTheServerToggle.test_the_production_volume_survives_its_server_toggle`, Terraform `location.tftest.hcl` per dispatch |
| 3 | ADDED | Declaring the existing volume's location changes nothing | Uncovered | Unchanged; same static test; the plan outcome itself is a real-plan observation (not readable statically) |
| 4 | ADDED | Re-enabling the server does not replace the kept volume | Uncovered | Unchanged; same static test |
| 5 | MODIFIED *Conditional Volume Creation* | Toggle enabled creates the volume | Uncovered | Unchanged (MODIFIED only for its citation); Terraform module tests per dispatch |
| 6 | MODIFIED | Volume toggle disabled creates nothing | Uncovered | Unchanged; Terraform module tests per dispatch |
| 7 | MODIFIED | Disabling the server keeps the production volume | Uncovered | Unchanged; `test_basis_api_durable_store.TestProductionVolumeSurvivesTheServerToggle.test_the_production_volume_survives_its_server_toggle`, `...test_the_production_volume_server_reference_is_null_without_a_server` |
| 8 | MODIFIED | Disabling the server also removes the volume | Uncovered | Unchanged; `test_basis_api_durable_store.TestProductionVolumeSurvivesTheServerToggle.test_the_staging_volume_stays_coupled_to_its_server` |
| 9 | MODIFIED | Re-enabling requires no lost configuration | Uncovered | Unchanged; existing coverage not identified by this search |

The MODIFIED requirement's one revised sentence (its citation of the renamed requirement) is not a scenario and is asserted by no test here, for the reason under "Deliberately untested" (it lives in `openspec/` and is merged at archive).
