# Test plan: report-an-absent-tailscale-auth-key

Derived from this change's delta specification for `iac-host-configuration` (one MODIFIED requirement, *A Role's Absent Required Input Is Reported by Name*) at commit `af31573`, before any implementation, by an author who did not read `ansible/roles/tailscale/tasks/main.yml`. This file is not an artifact the OpenSpec schema knows about: `openspec instructions apply` will not list it, so it has to be read on purpose before implementing.

Nothing here edits, deletes or disables an existing test. The pass is additive only.

## Tests written

| File | Runner | Selects with |
|---|---|---|
| `ansible/roles/tailscale/molecule/absent-auth-key/` (`molecule.yml`, `converge.yml`, `verify.yml`) | Molecule | `ansible/scripts/run-molecule test -s absent-auth-key`, run from `ansible/roles/tailscale` |
| `ansible/roles/tailscale/molecule/empty-auth-key/` (`molecule.yml`, `converge.yml`, `verify.yml`) | Molecule | `ansible/scripts/run-molecule test -s empty-auth-key`, run from `ansible/roles/tailscale` |
| `.github/tests/test_the_auth_key_check_shares_the_join_condition.py` | unittest | `python3 -m unittest discover --start-directory .github/tests -p test_the_auth_key_check_shares_the_join_condition.py -k <Class>.<test>`, run from the repository root |

Static tests, by selectable name (prefix `-k`):

- `TestTheCheckAndTheJoinShareOneCondition.test_the_tasks_file_exists`
- `TestTheCheckAndTheJoinShareOneCondition.test_the_join_is_gated_by_the_fact_alone`
- `TestTheCheckAndTheJoinShareOneCondition.test_the_check_is_gated_by_the_fact_alone`
- `TestTheCheckAndTheJoinShareOneCondition.test_the_fact_is_set_once_after_the_status_read_and_before_both`
- `TestTheCheckAndTheJoinShareOneCondition.test_the_check_precedes_the_join`
- `TestTheCheckAndTheJoinShareOneCondition.test_nothing_before_the_check_reads_the_key`
- `TestTheCheckAndTheJoinShareOneCondition.test_the_diagnostic_interpolates_nothing_from_the_key`
- `TestTheChecksCanFail.*` — twelve fixture-driven discriminators: two conforming fixtures (flat, and with the join inside a `block`) on which every check must pass, and one mutation per check: expression duplicated onto the join, check restating the condition, check after the join, fact set twice, fact set before the status read, fact set after the check, check missing, key read before the check, key condition folded into the fact, diagnostic interpolating the key. The three mutations tasks.md 1.3 names are among them.

## Which tests each task must turn green

- **2.1** (fact, join's `when:` reduced): `test_the_join_is_gated_by_the_fact_alone`, `test_the_fact_is_set_once_after_the_status_read_and_before_both`.
- **2.2** (the assert): `test_the_check_is_gated_by_the_fact_alone`, `test_the_check_precedes_the_join`, `test_nothing_before_the_check_reads_the_key`, `test_the_diagnostic_interpolates_nothing_from_the_key`; and both Molecule scenarios, read by `verify: Executed: Successful` in DETAILS and exit 0.
- **Obsolete list below**: two existing tests in `test_the_matrix_runs_the_roles_a_pull_request_owes.py` go red as soon as these scenarios exist, independent of 2.1–2.2. They need an implementer's decision; see the obsolete list.

## Scenario accounting

The delta's requirement carries six scenarios. Each is accounted for once.

| # | Scenario | Accounted for by |
|---|---|---|
| 1 | A required input is not supplied | **Covered by existing tests, none written here.** The scenario's text is unchanged by the delta, and it concerns an input consumed on every run, which `tailscale_auth_key` is not. Existing cover: `ansible/roles/hardening/molecule/absent-ssh-cidrs/` (`run-molecule test -s absent-ssh-cidrs` from `ansible/roles/hardening`) and the other existing `absent-*` scenarios. |
| 2 | An input consumed only under a condition is not demanded when that condition does not hold | **Covered statically**, by `TestTheCheckAndTheJoinShareOneCondition` (all six structural tests). No container can be a host already on the tailnet (design.md Decision 4), so the behaviour itself is **deliberately untested** at Molecule level; the static read establishes that the check cannot fire on a run where the join would not run, not what the role does on a joined host. |
| 3 | An empty value the role gives a meaning to is not a missing input | **Covered by existing tests, none written here.** Unchanged by the delta, and the `tailscale` role gives an empty key no meaning (design.md Decision 2), so it is not an instance. Existing cover: `ansible/roles/platform_data_volume/molecule/no-device-discoverable/`. |
| 4 | The check precedes the tasks that consume the input | **Covered by existing tests, none written here.** The delta only rewrites its WHEN from "such a role" to an explicit "a role whose input with no safe default is consumed on every run" — a disambiguation, not a behaviour change, made necessary because the requirement now speaks of conditional inputs too. Existing cover: `hardening/molecule/absent-ssh-cidrs/verify.yml`, "Assert the host was not changed before the run stopped". For the conditional input, the MAY clause lets the check follow the role's install and start; "SHALL still precede the consuming step" is covered by `test_the_check_precedes_the_join` and by the Molecule `'assert' in failed_action` assertions. |
| 5 | An input consumed only under a condition is not supplied on a run where that condition holds | **Covered**: Molecule `absent-auth-key`; Molecule `empty-auth-key` (its `unsupplied` attempt); static `test_the_check_precedes_the_join`, `test_the_check_is_gated_by_the_fact_alone`, `test_the_diagnostic_interpolates_nothing_from_the_key`. |
| 6 | A blank value for an input the role gives no meaning to empty is not supplied | **Covered**: Molecule `empty-auth-key` (its `empty` and `blank` attempts, compared with its `unsupplied` attempt). |

Six scenarios in the delta, six accounted for.

## Assertion classification

Molecule `absent-auth-key/verify.yml`:

- Premise guard, instance's `BackendState` is not `Running` — **derived** (design.md Context's measurement; the WHEN's "host is not yet in the state that step establishes").
- `outcome == "failed"` — **specified** ("the run SHALL fail"). Not discriminating on its own: the unfixed role also fails.
- `'assert' in failed_action` — **specified** in substance ("fail before that step ... rather than with whatever error ... the consuming step would raise"); that the check is an `assert` action is **derived** (tasks.md section 1 fixes it).
- `failed_no_log in ["False", "None"]` — **specified** ("including a suppressed one"). The read from the failed task's `no_log` rather than from a `censored` result field is a repair made during this pass; see *Discriminator findings*.
- Message contains `tailscale_auth_key` — **specified** ("a message naming the input").
- Message contains `-e tailscale_auth_key` — the obligation "how to supply it" is **specified**; this literal form is **derived** (design.md Decision 3).

Molecule `empty-auth-key/verify.yml`: the same premise guard (**derived**); per attempt (`unsupplied`, `empty`, `blank`), the same five outcome assertions with the same classifications — for `empty` and `blank` they are **specified** through "the same diagnostic as when the input was not supplied at all", which imports scenario 5's THEN; and for `empty` and `blank`, failed task name and message identical to `unsupplied`'s — **specified** ("the same diagnostic"). Reading "same" as byte-identical message is **derived**, defensible because design.md Decision 3 has the message interpolate nothing from the key.

Static module (each also annotated in its docstring):

- Join's `when:` is exactly `tailscale_join_required` — referencing one stated condition is **specified**; the exact form and the fact name are **derived** (tasks.md 1.3, design.md Decision 1).
- Check's `when:` is exactly the fact — **specified** ("under exactly the condition ... referenced by both"); form **derived**.
- Fact set by exactly one task, after the task registering `tailscale_status_check`, before check and join — "stated once" **specified**; the register name and ordering **derived** (design.md Context, Decision 1; tasks.md 1.3).
- Check precedes the join — **specified** ("it SHALL still precede the consuming step").
- No task before the check references the key — **specified** ("SHALL NOT be made to demand it on such a run"); bounded to tasks before the check by tasks.md 1.3 (**derived**).
- No Jinja expression in the check's messages mentions the key — **specified** ("the diagnostic SHALL NOT disclose the input's value"); this static form is **derived**.

Deliberately untested:

- Scenario 2's behaviour on a host actually on the tailnet — no container can be one (design.md Decision 4, Non-Goals).
- Non-disclosure of a supplied key's value at run time — the check fires only for blank values, so there is no value to disclose in any run a container can make; asserted statically instead.
- A rejected or malformed key — out of scope (design.md Non-Goals).
- The check under `--check` mode (design.md Decision 2's accepted behaviour change) — no scenario runs check mode; not a scenario of the delta.

Arrangement that is not an assertion: each converge block carries `timeout: 300`, so that before implementation a `tailscale up` that waited for an interactive login would end as a recorded `command` failure rather than hang. In the red runs it did not wait — the join exited non-zero — so the bound was not reached.

## Discriminator findings

- **A `censored` field recorded from `ansible_failed_result` discriminated nothing, and was replaced.** The first red run recorded `failed_censored: ""` for the unfixed role's join although the console printed `censored`: under the pinned ansible-core 2.21.3, `ansible_failed_result` inside a `rescue` is the uncensored result. The scenario now records `ansible_failed_task.no_log`, which read `"True"` for the join on the second red run, so the no_log assertion fails on the unfixed role (it is reached only after the `assert`-action assertion, which fails first).
- **The static checks discriminate on fixtures**: all twelve `TestTheChecksCanFail` tests pass at authoring — each check passes the conforming fixtures and fails its mutation.
- **The static checks are red on real content at authoring, on these properties**: no task sets `tailscale_join_required`; no `assert` on `tailscale_auth_key` exists; the join is gated by the four-limb expression rather than the fact. `test_the_tasks_file_exists` is green (the file exists). Five of the six structural tests are red because their target is absent; `test_the_join_is_gated_by_the_fact_alone` is red because the join's `when:` is the wrong value.
- **The Molecule scenarios are red at authoring on the right property**: both converge and reach `verify`; the premise guard passes (instance not `Running`); `outcome == "failed"` passes (it does not discriminate, as stated); `'assert' in failed_action` fails because every attempt failed at *Bring the host onto the tailnet*, action `ansible.builtin.command`, `no_log` true.

## Task 1.4: role selection for a tailscale-only diff

Run read-only, with the scenarios present in the tree, as `python3 ansible/scripts/select_molecule_roles.py --changed-files '<json>'` from the repository root:

- `["ansible/roles/tailscale/tasks/main.yml"]` → `["tailscale"]`
- `["ansible/roles/tailscale/defaults/main.yml"]` → `["tailscale"]`
- `["ansible/roles/tailscale/README.md"]` → `["tailscale"]`
- `["ansible/roles/tailscale/molecule/absent-auth-key/converge.yml"]` → `["tailscale"]`
- `["ansible/roles/tailscale/molecule/empty-auth-key/verify.yml"]` → `["tailscale"]`
- the three-path combination of `tasks/main.yml`, `molecule/absent-auth-key/molecule.yml` and `README.md` → `["tailscale"]`

So the selector picks `tailscale`, and no exclusion inside the selector drops any of those paths. Not established here: whether the workflow-level path filter in `.github/workflows/ansible-verify.yml` (the layer before the selector) excludes any path under `ansible/roles/tailscale/` — that file is outside this author's read set. Task 2.4 should confirm it.

## Obsolete tests

Each entry is a **candidate for human confirmation**, not a conclusion. Search bound: `.github/tests/*.py` and `ansible/roles/*/molecule/`, by grep for `tailscale`, for the retired sentence "Reporting that class well is a separate obligation", and for the requirement's name.

1. `test_the_matrix_runs_the_roles_a_pull_request_owes.TestARoleNothingConvergesAndNothingTestsWidensOnItsOwn` — both tests, `test_a_change_confined_to_it_runs_every_role` and `test_it_does_not_widen_a_diff_that_also_touches_a_role_that_can_be_run`. **Red as soon as this change's scenarios exist.** Superseded by: not the `iac-host-configuration` delta's text but the change's own effect, proposal.md's "The role gets its first Molecule scenarios". Evidence: the class's `setUp` asserts `assertNotIn("tailscale", roles_with_molecule_scenarios())`, with `UNVERIFIABLE = "tailscale"`, and its docstring says `tailscale` is named because it is the tree's live instance of a role with no scenarios. After this change no role in the tree lacks scenarios (`ansible/roles/*/` listed: every role other than `tailscale` already has `molecule/`), so the `iac-cicd-pipeline` scenarios it traces to ("A change to a role that nothing converges and nothing tests runs every role", "An unverifiable role alongside a verifiable one does not widen the run") still stand but lose their live instance. The test's own failure message says this is "an edit to this check, not a defect in the selector"; the obvious repair is a fixture tree, which is an edit to an existing test and so is the implementer's decision, not this pass's.
   **Disposition (implementer):** confirmed obsolete in its premise, not its requirement. Rewritten onto a fixture tree in `78a69ad` (a role nothing converges beside one whose closure is the whole suite and one whose closure is itself), with what each test asserts unchanged; both pass.
2. No test asserts the superseded sentence of the MODIFIED requirement (that reporting a conditionally consumed input "is a separate obligation this requirement does not make"). Searched as above; **none was found by this search**, which also found no test asserting that `tailscale` has no check on its key.

Not obsolete, noted for the implementer: `.github/tests/test_the_hosts_own_name_is_set_by_the_converge.py` says in prose (module docstring and `TestTheReportedNameIsPinnedRatherThanInherited`'s docstring) that `tailscale` has no Molecule scenario. No assertion depends on it; the prose goes stale with this change. `ansible/roles/hardening/molecule/no-automatic-reboot/converge.yml` cites scenario 2 by its title, which the delta leaves unchanged.

## Baseline

- Static suite, **full**, at `af31573` before any file was written: `python3 -m unittest discover --start-directory .github/tests` — 1897 tests, OK.
- Molecule, **none taken for `tailscale`**: the role had no `molecule/` directory, so there was nothing to run. No other role's scenarios bear on this change.
- After writing, static suite full: 1916 tests, 8 failures — the six structural tests above (expected) and the two existing tests in obsolete entry 1 (caused by the new scenario directories, not by any edit).
- After writing, Molecule, each scenario individually, then `ansible/scripts/run-molecule destroy --all` (exit 0; no `tailscale` container left in `docker ps`): `absent-auth-key` exit 2, `converge: Executed: Successful`, `verify: Executed: Failed` at "Assert the failure came from an explicit check, not from the join"; `empty-auth-key` exit 2, `converge: Executed: Successful`, `verify: Executed: Failed` at "Assert each failure came from an explicit check, not from the join" for all three attempts. `ansible-lint roles/tailscale/molecule/` (from `ansible/`): passed, production profile.

## Unresolved project questions

- **Three attempts in `empty-auth-key`, where design.md Decision 4 says two.** An `unsupplied` attempt runs first so "the same diagnostic as when the input was not supplied at all" is a direct comparison rather than one against another container. Assumption: test arrangement may extend the design's description. Depends on it: `empty-auth-key`'s "Assert a blank key gets the same diagnostic as an unsupplied one". **Implementer:** accepted; the third attempt adds a comparison and removes none of the two Decision 4 names.
- **A `when:` inherited from an enclosing `block` counts as the task's own.** design.md Decision 1 rejects a block, but the delta does not; the static check accepts either. Assumption: the delta governs. Depends on it: `test_the_join_is_gated_by_the_fact_alone`, `test_the_check_is_gated_by_the_fact_alone`, `TestTheChecksCanFail.test_a_conforming_role_whose_join_sits_in_a_block_passes`.
- **The workflow-level path filter** in `ansible-verify.yml` was not inspected (see task 1.4). Assumption: none; left to task 2.4. **Implementer:** checked in task 2.4; the filter includes `ansible/**` and none of its exclusions reach the role.
- **No stack skill for Molecule specifically**; the library's `ansible` skill was loaded alongside `testing`.

## Missing shared arrangement

The dispatch named no shared arrangement, and AGENTS.md (Testing) states the project has none in any suite. Every entry below is declared locally; there is no home to propose.

**Disposition, all six entries: kept local.** Reason: this project records no shared test arrangement in any suite (`AGENTS.md`, Testing), and creating one is a decision about its testing strategy, not a step of this change. `docs/backlog/`'s `share-the-static-suites-test-arrangement` is the change that would create one for the static suite.

1. `_TolerantLoader` and `_construct_tagged` in `.github/tests/test_the_auth_key_check_shares_the_join_condition.py` — stand in for a YAML loader that tolerates Ansible tags. Used by every `TestTheCheckAndTheJoinShareOneCondition` and `TestTheChecksCanFail` test. Found in test module `test_a_pending_reboot_is_noticed.py` (same shape); not imported, per the rule. Near-miss in shared arrangement: none exists. Proposed home: none to propose.
2. `load_tasks`, `as_list`, `action_of`, `strings_in`, `references`, `is_join`, `is_key_check`, `sets_fact`, `when_is_exactly_the_fact`, `describe`, with constants `ROOT`, `TASKS`, `FACT`, `KEY`, `STATUS_REGISTER`, `ASSERT_ACTIONS`, `SET_FACT_ACTIONS`, `COMMAND_ACTIONS`, `TASK_KEYWORDS`, `BLOCK_KEYS` — same file; stand in for a reader of an Ansible tasks file (block-flattening, action identification). Used by all tests in that file. Similar reading of `tailscale up` exists in test module `test_the_hosts_own_name_is_set_by_the_converge.py` (`JOIN_COMMAND`, `commands_in`); not imported. Proposed home: none to propose.
3. `STATUS_READ`, `SET_FACT`, `CHECK`, `JOIN`, `DUPLICATED_JOIN` fixtures and `TestTheChecksCanFail.run_over` — same file; stand in for a conforming and mutated `tailscale` tasks file. Used by `TestTheChecksCanFail.*`. Not found elsewhere. Proposed home: none to propose.
4. The outcome-recording `block`/`rescue` (records `outcome`, `failed_task_name`, `failed_action`, `failed_msg`, `failed_no_log` to `/var/tmp/molecule-tailscale-*-outcome.json`) — in `ansible/roles/tailscale/molecule/absent-auth-key/converge.yml` and `ansible/roles/tailscale/molecule/empty-auth-key/converge.yml`; stands in for a channel from converge to verify. Used by both scenarios. Found in `ansible/roles/hardening/molecule/absent-ssh-cidrs/converge.yml` (which cites `deploy_user/molecule/ghcr-credential-rejected` as its origin); extended here with `failed_no_log`, because that precedent's fields cannot tell a suppressed failure apart (see *Discriminator findings*). Proposed home: none to propose.
5. The premise guard ("Read the instance's tailnet status" plus "Assert the premise ...") — in both `verify.yml` files; stands in for a check that the instance is off the tailnet. Used by both scenarios. Not found elsewhere. Proposed home: none to propose.
6. The platform, provisioner and `test_sequence` block of each `molecule.yml` — stands in for the repository's standard scenario configuration. Copied from `hardening/molecule/absent-ssh-cidrs/molecule.yml`, as every scenario in the repository repeats it. Proposed home: none to propose.

## Reads outside the strict read set, disclosed

- `ansible/roles/hardening/molecule/absent-ssh-cidrs/` read in full, as the precedent the dispatch named; other roles' `molecule/` directories grepped for the obsolete search. Test code, not the implementation under test.
- Two comment lines of `.github/workflows/ansible-verify.yml` surfaced by a grep for `README`; the header of `ansible/scripts/run-molecule`.
- The implementation's current state was not read, but this pass's own red runs reported part of it: the static failure message printed the join's current `when:` expression, and the Molecule logs list the role's task names. Every assertion had been written before those outputs were seen; the only change made afterwards (the no_log repair) was made because of how Ansible behaves, not how the role is shaped.
