# Test plan: make-a-rotated-secret-reach-the-running-service

Derived by an author other than the implementer, from the two delta specs at commit `8824298` (the committed approved plan), before any implementation. This file is not an artifact the OpenSpec schema knows about; `openspec instructions apply` will not surface it.

- Test command: `python3 -m unittest discover --start-directory .github/tests`, from the repository root.
- New module: `.github/tests/test_a_rotated_secret_reaches_the_running_service.py` (the only file this pass added besides this one).
- Select one test with `-k <test_name>` on the command above, e.g. `python3 -m unittest discover --start-directory .github/tests -k test_the_digest_moves_exactly_when_its_own_values_move`. Identifiers below are `Class.test_name` within that module.

## Baseline

Full suite at `8824298`, clean tree, before this module was written: **1737 tests, OK** (about 36 s).

After adding the module: **1765 tests, 6 failures**, all in the new module, all listed below as awaiting implementation. Every pre-existing test remains green.

## What the implementation must make pass

| Task | Test (module `test_a_rotated_secret_reaches_the_running_service`) | Red now because |
|---|---|---|
| 2.2 | `TestEveryInterpolatedValueIsCoveredByTheDigestLabel.test_every_service_interpolating_a_value_carries_the_digest_label` | `alertmanager` interpolates `DEADMANSWITCH_URL`, `SLACK_WEBHOOK_URL` and carries no `platform.secret-digest` |
| 2.2 | `TestEveryInterpolatedValueIsCoveredByTheDigestLabel.test_the_digest_variable_is_named_as_decision_one_names_it` | no label, so no `ALERTMANAGER_SECRET_DIGEST` reference |
| 2.1 | `TestTheDeployComputesTheDigestFromExactlyThoseValues.test_the_rendered_digest_is_decision_twos_digest_of_exactly_the_interpolated_values` | executed render step writes no `ALERTMANAGER_SECRET_DIGEST` |
| 2.1 | `TestTheDeployComputesTheDigestFromExactlyThoseValues.test_the_digest_moves_exactly_when_its_own_values_move` | same |
| 2.1 | `TestTheDeployComputesTheDigestFromExactlyThoseValues.test_the_digest_is_written_through_the_escaping_point_and_nowhere_else` | `render` is called 0 times for it |
| 3.1 | `TestTheDashboardSetsItsDeliveredCredentialOnEveryStart.test_the_dashboard_entrypoint_sets_the_password_over_stdin_before_the_server` | `grafana` overrides no entrypoint |

Green now and must stay green: `TestNoLinePrintsTheDigest.test_no_line_of_the_workflow_prints_the_digest` (a static read whose subject does not exist yet; its discriminating power is established by the fixture tests below, not by this pass), and all 22 tests of `TestTheseReadsDiscriminate` (fixture-driven, read no committed file; passing is not coverage of the change).

### Constraint the implementation must also meet (from existing tests)

`test_the_rendered_env_survives_its_parser.TestNoLineEmitsARenderedValueOrItsEscapedForm.test_nothing_but_the_assignment_emits_the_escaped_value` flags **any** `printf`/`echo`/`cat`/`tee` line in the render step that expands a step `env:` name. The spelling tasks.md 2.1 suggests — `read -r digest _ < <(printf ... | sha256sum)` with the values as `printf` arguments — **fails that existing test** (checked by running its predicate over that spelling). A here-string avoids it and also avoids `$(`: `read -r digest _ < <(sha256sum <<<"DEADMANSWITCH_URL=${DEADMANSWITCH_URL}"$'\n'"SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}")`, then `render ALERTMANAGER_SECRET_DIGEST "${digest:0:12}"`. That is the shape of this module's `CONFORMING_BODY`, which is shown here to satisfy both. This is a finding about tasks.md's example, not an edit to it.

## Scenarios (15 in the delta specs, 15 accounted for)

### iac-platform-deploy-pipeline — A Shipped Configuration Change Is Visible to the Container Runtime (MODIFIED)

1. **A configuration-only change reaches the running service** — text unchanged by this delta. Covered by existing tests, not re-written: `test_shipped_config_reaches_the_container.TestTheChecksumCoversEveryConfigTheServiceMounts.test_editing_any_one_of_a_services_configs_moves_that_services_checksum`, `test_shipped_config_reaches_the_container.TestTheChecksumFramesEachConfigByName.test_a_block_moved_between_two_of_a_services_configs_moves_the_checksum`. Green at baseline.
2. **Only the service whose configuration changed is replaced** — unchanged. Covered by existing `test_shipped_config_reaches_the_container.TestEachChecksumIsAFunctionOfThatServicesOwnConfigsAlone.test_editing_one_services_configuration_moves_only_its_own_checksum`.
3. **A stale marker fails before it reaches a deploy** — unchanged. Covered by existing `test_shipped_config_reaches_the_container.TestTheChecksumEqualsTheConfigurationItCovers.test_every_committed_checksum_equals_a_recomputation_from_the_content` and `TestTheChecksumCheckIsARealReadOfTheConfiguration.test_an_edited_rule_with_the_label_left_alone_is_caught`.
4. **A rotated value interpolated into embedded configuration reaches the running service** — covered as far as the definition: `TestTheDeployComputesTheDigestFromExactlyThoseValues.test_the_digest_moves_exactly_when_its_own_values_move` (rotating each interpolated value moves the rendered digest) together with `TestEveryInterpolatedValueIsCoveredByTheDigestLabel.test_every_service_interpolating_a_value_carries_the_digest_label` (the label interpolates it, so the service definition moves). That Compose then replaces the container and the new value reaches it is **not testable here** (running container); confirmed by tasks 2.4 and 7.2.
5. **A deploy rotating no interpolated value replaces nothing on that account** — covered: `test_the_digest_moves_exactly_when_its_own_values_move` (same values rendered twice give the same digest).
6. **Every interpolated value is covered** — covered: `test_every_service_interpolating_a_value_carries_the_digest_label`, `test_the_rendered_digest_is_decision_twos_digest_of_exactly_the_interpolated_values`, `test_the_digest_moves_exactly_when_its_own_values_move` (a value only another service interpolates does not move it).
7. **The deploy-time property discloses no value** — covered: `test_the_digest_is_written_through_the_escaping_point_and_nowhere_else`, `test_the_rendered_digest_is_decision_twos_digest_of_exactly_the_interpolated_values` (SHA-256, and the run's stdout/stderr/`GITHUB_*` files must not carry the digest), `TestNoLinePrintsTheDigest.test_no_line_of_the_workflow_prints_the_digest`.

### iac-platform-services — Metrics Dashboards Are Available (MODIFIED)

8. **An operator views current health** — unchanged; runtime behaviour, not testable in this suite. No test written; none found by this search.
9. **The dashboard interface is not reachable from the public internet** — unchanged; runtime. No test written by this pass.
10. **The dashboard interface has no default credential** — unchanged. Bearing existing test: `test_the_platform_stack_deploys_per_stack.TestTheSecretSetIsEstablishedBeforeAnythingIsWritten.test_the_set_is_every_secret_backed_value_the_deploy_consumes`. No test written.
11. **A generated link addresses the host, not the viewer's own machine** — unchanged; runtime. No test written.
12. **The configured base URL is not a literal that ignores where the interface is published** — unchanged. Existing: `test_ci_configuration.TestDashboardBaseUrlIsNotALiteralAddress.test_the_configured_base_url_is_derived_from_where_the_interface_is_published`.
13. **A rotated dashboard credential replaces the previous one** — **uncovered**: whether Grafana accepts the new and rejects the old credential is a running container's property; this suite may not spawn containers. Confirmed by tasks 3.2 and 7.1. The requirement's static shape is asserted by `TestTheDashboardSetsItsDeliveredCredentialOnEveryStart.test_the_dashboard_entrypoint_sets_the_password_over_stdin_before_the_server`.
14. **A first start accepts the delivered credential** — **uncovered**, same reason; task 3.2 (first-boot row).
15. **A credential that cannot be applied fails the deploy** — **uncovered** as behaviour (task 3.2, the three-character password); the `&&` shape that produces it is asserted by the dashboard test above.

## Assertion classification

SPECIFIED (traces to delta text): label on exactly the interpolating services; label references one variable that is not itself an interpolated value; digest from exactly the interpolated values; moves when any of them moves and only then; stable when nothing moves; written through the escaping point and by no other route; not printed by any workflow line nor present in the run's output; Grafana resets on every start, from its own environment, over stdin, server only on success, nothing in the definition.

DERIVED (traces to design.md / tasks.md): label key `platform.secret-digest` and variable name `<SERVICE>_SECRET_DIGEST` (Decision 1); digest form SHA-256 / sorted `name=value\n` / 12 hex / raw value rather than escaped (Decision 2 — the dummy values carry `$ " \ ' #` and a space so a digest of the escaped form fails); `set -x` in the render step counts as printing; `grafana cli`/`grafana-cli ... reset-admin-password --password-from-stdin`, a `printf`/`echo` feeder, `&& [exec] /run.sh`, `$$GF_SECURITY_ADMIN_PASSWORD`, and the wrapper being the `entrypoint` (Decision 3); `SERVICES_INTERPOLATING_TODAY = ("alertmanager",)` (design.md Context), used only by `test_discovery_agrees_with_what_the_design_says_qualifies_today`.

DELIBERATELY UNTESTED: container replacement, Alertmanager using the new URL, Grafana accepting/rejecting credentials, session survival (non-goal) — runtime, see scenarios 4 and 13-15. Whether a future low-entropy interpolated value is recoverable from the unsalted digest (Decision 2's stated limit) — not statically decidable.

### Fixture-driven discriminators (`TestTheseReadsDiscriminate`, all green)

Task 1.1: `test_a_config_gaining_a_braced_reference_without_the_label_is_caught`, `test_a_config_gaining_a_bare_reference_without_the_label_is_caught`, `test_the_label_on_a_service_interpolating_nothing_is_caught`, `test_a_label_carrying_the_secret_itself_is_caught`, `test_the_committed_stack_with_prometheus_interpolating_is_caught` (copy of the committed file, `${X}` and `$X`), `test_the_committed_stack_with_a_label_on_postgres_is_caught`, `test_the_conforming_stack_reports_no_label_offence` (shows `$$labels` does not qualify), `test_the_detector_reads_compose_interpolation`.
Task 1.2: `test_a_third_interpolated_name_the_step_does_not_digest_is_caught` (on a fixture `alertmanager_config`, not on the committed one — the committed workflow does not compute a digest yet, so a failure there would not be attributable), `test_names_out_of_sorted_order_are_caught`, `test_a_digest_written_into_the_file_other_than_through_render_is_caught`, `test_the_conforming_render_step_reports_no_digest_offence`.
Task 1.3: `test_a_step_that_echoes_the_digest_is_caught`, `test_xtrace_in_the_render_step_is_caught`.
Task 1.4: `test_a_password_passed_as_an_argument_is_caught`, `test_a_server_started_regardless_of_the_reset_is_caught` (`;` for `&&`), `test_an_env_file_value_written_into_the_wrapper_is_caught` (`${GRAFANA_ADMIN_PASSWORD}`), `test_a_single_dollar_reference_is_caught`, `test_no_entrypoint_at_all_is_caught`, `test_the_conforming_wrapper_reports_no_offence`.

Observed red at authoring (recorded per the testing floor): the six tests in the first table are red on the properties named there; the discriminators above stay in the suite after they go green.

## Obsolete tests

Candidates for human confirmation: **none found by this search** — which is not the same as none existing. The superseded text is the current requirement's paragraph stating that "Changing a secret that an embedded configuration interpolates therefore does NOT cause the service to be replaced" (replaced by the "Such values SHALL be covered separately" paragraph), and the absence of any credential-reconciliation obligation in *Metrics Dashboards Are Available*. Searched `.github/tests/*.py` only, for `replaces no container`, `first boot`, `rotat`, `entrypoint`, `GF_SECURITY_ADMIN_PASSWORD`, `admin_password`, `SLACK_WEBHOOK_URL`, `DEADMANSWITCH_URL`, `run.sh`, `reset-admin-password`, `force-recreate`, `Appendix A`, `platform/README`. Hits were inspected; none asserts the superseded behaviour (the `Appendix A` hits in `test_the_rebuild_runbook_records_its_rehearsal.py` read the check register's periods and Grafana's store, not a rotation step; `test_shipped_config_reaches_the_container.py` asserts only the committed checksum, which this delta keeps). No earlier `test-plan.md` was supplied.

## Unresolved project questions

1. **Executing a workflow step in this suite.** The digest tests run the render step's `run:` body under `bash --noprofile --norc -eo pipefail` in a temporary directory, with `${{ ... }}` expressions replaced by the literal `EXPR`, every name in the workflow/job/step `env:` and every interpolated name set to a dummy value (names ending `ADDRESS` get `100.64.x.y`), and `GITHUB_OUTPUT`/`ENV`/`STEP_SUMMARY`/`PATH` pointed at temp files. Assumption: this is within the suite's rules (bash is in the suite's `SPAWNABLE` set and the audit passes), and the step stays executable that way. If the implementation makes the step depend on something else (a tool not on a CI runner's PATH, a value with a validated format other than an address), the three executed tests fail with the step's stderr — a harness gap, not a digest defect. Depends: `test_the_rendered_digest_is_decision_twos_digest_of_exactly_the_interpolated_values`, `test_the_digest_moves_exactly_when_its_own_values_move`.
2. **Grafana's shell and server entry.** Assumed `/run.sh` remains the image's entrypoint and the feeder is `printf`/`echo` (Decision 3). Depends: the dashboard test.
3. **No stack-specific skill.** The library carries no skill for Compose or GitHub Actions; this pass loaded `testing` and `python` only.

## Missing shared arrangement

The project has no shared test arrangement (stated in `AGENTS.md`), so there is no proposed home for any entry; each is declared in `.github/tests/test_a_rotated_secret_reaches_the_running_service.py`. Several were found as near-identical helpers in other **test modules**, which this pass may not import from; where so, that is named.

| Declared | Stands in for | Used by | Found in test module |
|---|---|---|---|
| `_repo_root`, `ROOT`, `PLATFORM_COMPOSE`, `PLATFORM_DEPLOY` | repository paths | every test reading committed files | `test_ci_configuration.py` (`ROOT`, `PLATFORM_COMPOSE`, `PLATFORM_DEPLOY`) |
| `load_yaml` | YAML file reader | same | `test_ci_configuration.py` |
| `services_of`, `mounted_config_names`, `config_content`, `service_labels` | Compose services / config mounts / inline content / labels readers | label, digest and dashboard tests | `test_ci_configuration.py` (`compose_services`, `service_config_mounts`, `stack_configs`); `test_shipped_config_reaches_the_container.py` (`service_labels`, `inline_config_content`) |
| `interpolated_names`, `interpolated_by_service`, `qualifying_services` | Compose interpolation detector | label and digest tests | not found elsewhere |
| `label_offences`, `digest_variable`, `expected_digest` | the label check and Decision 2's digest | label and digest tests | not found elsewhere |
| `ENV_FILE_REDIRECT`, `FUNCTION_DEFINITION`, `CALL`, `WORD`, `EMITTING`, `RUN_SCOPED_FILES`, `expands`, `code_lines`, `function_spans`, `env_file_block`, `steps_of`, `render_step`, `escaping_point`, `call_arguments` | render-step locator and shell-body readers | `test_the_digest_is_written_through_the_escaping_point_and_nowhere_else`, `test_no_line_of_the_workflow_prints_the_digest`, executed tests | `test_the_rendered_env_survives_its_parser.py` (`_redirect_to`, `FUNCTION_DEFINITION`, `CALL`, `WORD`, `EMITTING`, `env_file_block`, `shell_functions`, `sole_render_step`), `test_ci_configuration.py` (`steps`) |
| `route_offences`, `printing_offences`, `digest_sources`, `XTRACE` | digest route / print checks | as named | not found elsewhere |
| `RenderRun`, `run_render_step`, `supplied_names`, `dummy_values`, `EXPRESSION`, `GITHUB_FILES` | harness executing the render step with dummy secrets | the three executed tests and their discriminators | not found elsewhere |
| `wrapper_offences`, `RESET_PIPELINE`, `SERVER_ON_SUCCESS`, `SEGMENT_SPLIT`, `as_text`, `environment_names` | Grafana entrypoint reader | dashboard test and its discriminators | `test_ci_configuration.py` has `service_environment` (near-miss: returns values for one service by name from the committed file only; this needed a reader over a fixture dict) |
| `CONFORMING_DOCUMENT`, `CONFORMING_BODY`, `CONFORMING_WRAPPER`, `fixture_document`, `fixture_workflow` | conforming stack / render step / wrapper fixtures | `TestTheseReadsDiscriminate` | `test_the_rendered_env_survives_its_parser.py` has a `CONFORMING_BODY` and `conforming_workflow` (near-miss: no digest, no interpolating config) |

**Disposition, recorded by `apply`: every row above is kept local.** Reason: `AGENTS.md` states this project has no shared test arrangement in any suite, and creating one is a testing-strategy decision outside this change. `docs/backlog/`'s `share-the-static-suites-test-arrangement` is where the near-misses named in the last column would be promoted.
