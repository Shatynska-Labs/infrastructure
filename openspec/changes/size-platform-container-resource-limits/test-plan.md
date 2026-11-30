# Test plan: size-platform-container-resource-limits

Derived by an author other than the implementer, from the change's delta spec (`specs/iac-platform-services/spec.md`) at the plan commit `45002a9`, before any implementation existed. The author did not read `platform/docker-compose.yml` (see *Baseline*, for one incidental exposure through a failure message and what was done about it).

All new tests are in one module: `.github/tests/test_platform_services_declare_a_memory_limit.py`. Every test is runner-selectable from the repository root as `python3 -m unittest test_platform_services_declare_a_memory_limit.<Class>.<test>` with `.github/tests` as the start directory, or through discovery: `python3 -m unittest discover --start-directory .github/tests -p test_platform_services_declare_a_memory_limit.py`. Below, `M` abbreviates `test_platform_services_declare_a_memory_limit` and `C` abbreviates `test_the_container_alert_names_a_container`.

This file is not an artifact the OpenSpec schema knows about; `openspec instructions apply` does not list it.

## What the implementation must make pass, per task

| Task | Tests that must go from failing to passing |
|---|---|
| 2.1 limits | `M.TestEveryServiceDeclaresABoundedMemoryLimit.test_every_service_declares_a_limit_and_no_swap_beyond_it`, `M.TestEveryServiceDeclaresABoundedMemoryLimit.test_every_limit_is_declared_as_a_service_level_mem_limit`, `M.TestALimitsEvidenceIsRecordedBesideIt.test_each_limit_is_the_size_the_change_derived` |
| 2.2 evidence comments | `M.TestALimitsEvidenceIsRecordedBesideIt.test_every_limit_has_a_figure_and_its_date_beside_it`, `M.TestALimitsEvidenceIsRecordedBesideIt.test_every_comment_records_the_reading_this_change_sized_from`, `M.TestALimitsEvidenceIsRecordedBesideIt.test_the_stack_cites_the_requirement_its_limits_are_sized_under` |
| 3.1 near-limit alert | every test in `M.TestAContainerApproachingItsMemoryLimitTriggersAnAlert` (7), and `M.TestAContainerWithNoMemoryLimitRaisesNoNearLimitAlert.test_the_limit_series_drops_unlimited_containers_before_the_division` |
| 3.2 dashboard | `M.TestTheContainerHealthDashboardShowsEachLimit.test_the_memory_panel_plots_working_set_limit_and_usage` |
| 3.3 checksums | No new test. The existing `test_shipped_config_reaches_the_container.TestTheChecksumEqualsTheConfigurationItCovers.test_every_committed_checksum_equals_a_recomputation_from_the_content` recomputes the expected label from the config content, so it goes red as soon as 3.1 or 3.2 edits `prometheus_rules` or the dashboard config, and green again once 3.3 regenerates the labels. Its expected values are computed, not literal, so it needs no edit. |
| all | Every other test in the suite stays green, in particular all of `C`, which binds the new rule too (see scenario 9). |

Tests that already pass and must stay passing: `M.TestAServiceExceedingItsLimitDoesNotStarveTheHost.test_every_service_restarts_when_its_main_process_is_killed` and all 27 tests in `M.TestTheseChecksDiscriminate`.

## Scenario accounting

The delta has 11 scenarios: 3 + 1 under the two ADDED requirements, 7 under the MODIFIED one. All 11 are accounted for below. Five of the MODIFIED requirement's scenarios have the same text as the current spec, and existing tests already cover them; no new test was written for those.

| # | Requirement / scenario | Covered by | Notes |
|---|---|---|---|
| 1 | Shared-Stack Services Declare a Memory Limit / Every shared-stack service declares a bounded memory limit | `M.TestEveryServiceDeclaresABoundedMemoryLimit.test_every_service_declares_a_limit_and_no_swap_beyond_it`; discriminators `M.TestTheseChecksDiscriminate.test_a_bounded_service_is_accepted`, `.test_swap_beyond_the_limit_is_caught_in_every_form`, `.test_a_limit_in_the_deploy_section_is_a_limit_but_not_the_chosen_form`, `.test_an_unreadable_or_zero_limit_is_caught`, `.test_byte_values_are_read_in_every_unit_compose_accepts` | Red at authoring: no service declares a limit. |
| 2 | Shared-Stack Services Declare a Memory Limit / A platform service exceeding its limit does not starve the host | Partly: `M.TestAServiceExceedingItsLimitDoesNotStarveTheHost.test_every_service_restarts_when_its_main_process_is_killed` (static precondition of the AND clause), plus scenario 1's bound and no-swap pair; discriminator `M.TestTheseChecksDiscriminate.test_a_service_that_would_stay_down_after_a_kill_is_caught` | **Runtime part not tested here, on purpose:** that the kernel kills inside that service and no other container, that other containers' memory is untouched, and that the restart happens. Each needs a live host and is out of reach of a static suite. Tasks 6.1 and 6.2 verify it. The restart-policy test was green at authoring. |
| 3 | Shared-Stack Services Declare a Memory Limit / A newly added shared-stack service declares a memory limit | The test for scenario 1 is stated over every service, not a list; discriminator `M.TestTheseChecksDiscriminate.test_a_service_added_with_no_limit_is_caught` | |
| 4 | Shared-Stack Memory Limits Are Sized From Observation / A limit's evidence is recorded beside it | `M.TestALimitsEvidenceIsRecordedBesideIt.test_every_limit_has_a_figure_and_its_date_beside_it` (specified), plus derived `.test_every_comment_records_the_reading_this_change_sized_from`, `.test_the_stack_cites_the_requirement_its_limits_are_sized_under`, `.test_each_limit_is_the_size_the_change_derived`, `.test_no_limit_is_below_the_sizing_floor`; discriminators `M.TestTheseChecksDiscriminate.test_a_limit_with_no_evidence_beside_it_is_caught`, `.test_an_inline_comment_counts_as_beside_the_limit`, `.test_evidence_detail_is_checked`, `.test_a_limit_differing_from_the_design_is_caught`, `.test_a_limit_below_the_floor_is_caught` | Whether the recorded figures are true cannot be checked statically. `test_no_limit_is_below_the_sizing_floor` passes at authoring only because no limit exists yet. |
| 5 | Metrics-Based Alerting (MODIFIED) / Sustained per-application error rate triggers an alert | Existing: `C.TestSustainedApplicationErrorRateTriggersAnAlert.test_an_alert_reads_the_proxys_per_application_request_counts`, `C.TestSustainedApplicationErrorRateTriggersAnAlert.test_that_alert_waits_for_a_sustained_period_and_identifies_the_application` | Same text as the current spec. |
| 6 | Metrics-Based Alerting (MODIFIED) / A crash-looping container triggers an alert | Existing: `C.TestACrashLoopingContainerTriggersAnAlert.*` (3 tests) | Same text as the current spec. `test_that_alert_names_the_container_rather_than_describing_it_generically` applies to every `container_*` rule, so it binds the new rule as well. |
| 7 | Metrics-Based Alerting (MODIFIED) / A container approaching its memory limit triggers an alert | `M.TestAContainerApproachingItsMemoryLimitTriggersAnAlert.*` (7 tests); discriminators `M.TestTheseChecksDiscriminate.test_the_rule_design_md_gives_is_accepted`, `.test_a_rule_reading_only_one_of_the_two_series_is_not_the_near_limit_rule`, `.test_a_rule_firing_only_at_the_limit_is_caught`, `.test_an_immediate_or_anonymous_rule_is_caught`, `.test_matching_that_drops_the_name_is_caught`, `.test_an_unrestricted_series_is_caught`, `.test_the_compose_escaping_is_undone_before_the_rules_are_read`, `.test_a_stack_with_no_rules_fails_rather_than_reading_nothing` | New scenario. The rule is located by the two series it reads, not by its name. That it fires at runtime and reaches Slack is tested in task 6.2, not here. |
| 8 | Metrics-Based Alerting (MODIFIED) / A container with no memory limit raises no near-limit alert | `M.TestAContainerWithNoMemoryLimitRaisesNoNearLimitAlert.test_the_limit_series_drops_unlimited_containers_before_the_division`; discriminator `M.TestTheseChecksDiscriminate.test_an_unfiltered_or_misplaced_zero_filter_is_caught` | New scenario. The test checks the mechanism design.md gives (a parenthesised `> 0` filter), not the runtime outcome. Task 6.3 checks the runtime outcome (silence). |
| 9 | Metrics-Based Alerting (MODIFIED) / A control group that is not a container raises no container alert | Existing: `C.TestAControlGroupThatIsNotAContainerRaisesNoContainerAlert.*`, `C.TestEveryContainerSubjectRuleSelectsOnlyContainers.test_every_series_a_container_rule_reads_carries_a_container_name` (stated over every `container_*` rule, so it binds the new rule); new: `M.TestAContainerApproachingItsMemoryLimitTriggersAnAlert.test_every_series_it_reads_identifies_a_container` | Same text as the current spec. |
| 10 | Metrics-Based Alerting (MODIFIED) / Host resource pressure triggers an alert | Existing: `C.TestHostResourcePressureTriggersAnAlert.test_an_alert_reads_each_resource_the_scenario_names` | Same text as the current spec. |
| 11 | Metrics-Based Alerting (MODIFIED) / A metrics source becoming unreachable triggers an alert | Existing: `C.TestAnUnreachableMetricsSourceTriggersAnAlert.test_an_alert_reports_a_scrape_target_that_stopped_answering` | Same text as the current spec. |

No scenario reaches this change through a REMOVED or RENAMED delta, because the change has none.

The dashboard (task 3.2) traces to no scenario. Its test, `M.TestTheContainerHealthDashboardShowsEachLimit.test_the_memory_panel_plots_working_set_limit_and_usage`, is derived throughout from proposal.md and design.md's Dashboard section. Its discriminators are `M.TestTheseChecksDiscriminate.test_the_panel_design_md_gives_is_accepted`, `.test_a_panel_missing_a_series_or_a_legend_is_caught` and `.test_a_missing_dashboard_fails_rather_than_reading_nothing`.

## Assertion classification

Each test's docstring in the module carries its label. Summary:

- **Specified** (traces to delta SHALL text or scenarios): `test_every_service_declares_a_limit_and_no_swap_beyond_it`, `test_every_limit_has_a_figure_and_its_date_beside_it` (its ISO-8601 date form is derived), `test_an_alert_compares_working_set_with_the_declared_limit`, `test_that_alert_fires_at_a_fraction_short_of_the_limit` (its 0–1 form is derived), `test_that_alert_waits_for_a_sustained_period`, `test_that_alert_names_the_container`, `test_every_series_it_reads_identifies_a_container`. Their discriminators carry the same label.
- **Derived** (from design.md or tasks.md, or a guard no scenario states):
  - `test_every_limit_is_declared_as_a_service_level_mem_limit`: design.md, Compose attributes.
  - `test_each_limit_is_the_size_the_change_derived`: design.md's table and tasks.md 2.1. The values are literal, so a later resize has to edit this test; the reviewer may decide this assertion is too strict.
  - `test_no_limit_is_below_the_sizing_floor`: the 64 MiB floor.
  - `test_every_comment_records_the_reading_this_change_sized_from`: date 2026-11-30, at least two figures, PostgreSQL naming `shared_buffers`.
  - `test_the_stack_cites_the_requirement_its_limits_are_sized_under`: tasks.md 2.2.
  - `test_its_vector_matching_keeps_the_name_it_reports`: design.md's `on (id, name)` reasoning.
  - `test_the_rule_is_the_one_design_md_gives`: the name `ContainerNearMemoryLimit`, 0.9, `15m`, `warning`.
  - `test_the_limit_series_drops_unlimited_containers_before_the_division`: the scenario states the outcome; the parenthesised `> 0` form comes from design.md.
  - `test_every_service_restarts_when_its_main_process_is_killed`: inferred from scenario 2's AND clause.
  - The dashboard test.
  - Every non-vacuity guard and reader test in `M.TestTheseChecksDiscriminate`.
- **Deliberately untested:** the runtime parts of scenarios 2, 7 and 8 (OOM kill confined to the service, other containers unaffected, restart, the alert firing or staying silent, Slack delivery). The reason is that they need a live host and this suite may not spawn a container runtime or Prometheus. Tasks 6.1–6.3 verify them. Also untested: whether the recorded evidence figures are true.

Discriminator status: every check that reads the committed file has at least one fixture-driven discriminator in `M.TestTheseChecksDiscriminate`, and all of them pass, so the checks can fail on the property they assert. Fifteen checks were red at authoring, each on the property its own failure message names. One was green at authoring: the restart-policy check, whose fixture discriminator passes.

## Obsolete tests

**What the MODIFIED delta supersedes, compared with `openspec/specs/iac-platform-services/spec.md`:** nothing. The delta keeps all of the current requirement's text. It adds "a container approaching its memory limit" to the minimum list, adds one paragraph defining that, and adds the scenarios "A container approaching its memory limit triggers an alert" and "A container with no memory limit raises no near-limit alert". No scenario or sentence is removed or reworded. With no superseded behaviour, no test can assert any, so this is "no such test exists", not "none was found".

**The search done anyway, within `.github/tests/*.py`:**

- All of `C`, which covers this requirement. None of its assertions restates text the delta changes. None pins the exact set or count of alert rules: the only count, `C.TestTheseAssertionsAreARealReadOfTheFile.test_a_rule_restricted_on_both_halves_is_accepted`, reads a fixture.
- A grep of the suite for an allow-list of service keys or for `deploy`/`restart` constraints on the platform stack that `mem_limit`/`memswap_limit` would violate found none. This is a "none found by this search" result: the search was by grep, and `test_ci_configuration.py` (about 14k lines) was not read in full.
- `test_shipped_config_reaches_the_container.TestTheChecksumEqualsTheConfigurationItCovers.test_every_committed_checksum_equals_a_recomputation_from_the_content` will turn red during the change and is restored by task 3.3. It is **not obsolete** and its expected values need no edit, because they are recomputed from the content.

No earlier `test-plan.md` was supplied, so none was used as a mapping.

## Unresolved project questions

1. **What "beside" means for the evidence comment.** Assumed: the contiguous comment lines directly above the `mem_limit`/`memswap_limit` pair (where the two lines are adjacent), or an inline comment on either line. A comment placed below the pair, or separated from it by another key, fails. Depends on it: `test_every_limit_has_a_figure_and_its_date_beside_it`, `test_every_comment_records_the_reading_this_change_sized_from`.
2. **How the evidence is written.** Assumed: dates in ISO 8601 (`YYYY-MM-DD`), and figures written as a number with a unit (`MiB`, `MB`, `M`, `GiB`, …). Same tests as question 1.
3. **Where the citation sits.** tasks.md 2.2 can be read as one citation for the whole stack or one per comment. Assumed: the requirement name and `openspec/specs/iac-platform-services/spec.md` each appear at least once in the services section. Depends on it: `test_the_stack_cites_the_requirement_its_limits_are_sized_under`.
4. **How the threshold is expressed.** Assumed: a comparison against a constant strictly between 0 and 1, so a percentage form (`* 100 > 90`) fails. Depends on it: `test_that_alert_fires_at_a_fraction_short_of_the_limit`, `test_the_rule_is_the_one_design_md_gives`.
5. **How the dashboard is located.** Assumed: exactly one inline config whose JSON has `title: "Container health"`, and the "memory panel" is any panel plotting `container_memory_usage_bytes`, including panels nested in rows. Legends are checked by substring: `{{name}}` together with `working set`, `limit` or `usage`. Depends on it: `test_the_memory_panel_plots_working_set_limit_and_usage`.
6. **No limit inherited through a merge key or anchor.** Assumed: each service writes its own `mem_limit` line. The YAML-level checks resolve merge keys; the comment checks read raw text and would not see an inherited line.
7. **Stack-specific testing skill.** Python `unittest` is covered by the library's `python` skill, which was loaded. No further question.

The shared test arrangement raises no question: AGENTS.md states the project has none.

## Missing shared arrangement

The dispatch named no shared arrangement, and AGENTS.md states that none exists in any suite. So there is **no proposed home** for any entry below, and `apply` keeps each one local for that reason, unless `share-the-static-suites-test-arrangement` lands first. All entries are declared in `.github/tests/test_platform_services_declare_a_memory_limit.py`. None of the entries has a near-miss in a shared arrangement, because there is none.

| Declared name(s) | Stands in for | Used by | Found in a test module |
|---|---|---|---|
| `ROOT`, `PLATFORM_COMPOSE`, `compose_text`, `compose_document`, `compose_services`, `config_content` | Locating and parsing the committed stack definition and its inline configs | Every committed-file test in `M`; every fixture test through the `path` parameter | Yes: `test_ci_configuration.py` (`ROOT`, `PLATFORM_COMPOSE`, `compose_document`, `compose_services`, `stack_configs`, `config_content`). It is a test module, so it was restated, not imported. |
| `byte_value`, `declared_memory_limit`, `memory_limit_offences`, `limit_form_offences`, `limit_disagreements`, `limits_below_floor`, `EXPECTED_LIMITS`, `LIMIT_FLOOR` | Reading a service's memory limit and swap bound as Compose resolves them | `M.TestEveryServiceDeclaresABoundedMemoryLimit.*`, `M.TestALimitsEvidenceIsRecordedBesideIt.test_each_limit_is_the_size_the_change_derived`, `.test_no_limit_is_below_the_sizing_floor`, and their discriminators | No |
| `restarts_after_its_main_process_dies`, `services_with_no_restart_policy` | Reading a service's restart policy | `M.TestAServiceExceedingItsLimitDoesNotStarveTheHost.*`, `M.TestTheseChecksDiscriminate.test_a_service_that_would_stay_down_after_a_kill_is_caught` | No |
| `services_section`, `service_blocks`, `limit_comment`, `evidence_offences`, `evidence_detail_offences` | Reading the raw-text comment beside each limit, which YAML parsing drops | `M.TestALimitsEvidenceIsRecordedBesideIt.*` and their discriminators | No |
| `rules_content`, `alerting_rules`, `expression`, `annotations_text`, `metric_selectors`, `_split_matchers`, `_skip_quoted`, `_skip_group`, `restricts_to_a_named_container`, `duration_is_immediate` | Reading the `prometheus_rules` rule file and PromQL selectors | `M.TestAContainerApproachingItsMemoryLimitTriggersAnAlert.*`, `M.TestAContainerWithNoMemoryLimitRaisesNoNearLimitAlert.*`, the dashboard reader, and their discriminators | Yes: `test_the_container_alert_names_a_container.py` (a test module; restated, not imported). `restricts_to_a_named_container` was simplified: an unreadable matcher counts as not restricting, rather than as a separate "unreadable" verdict. |
| `near_limit_rules`, `fraction_thresholds`, `unfiltered_limit_selectors`, `matching_drops_the_name` | Locating the near-limit rule and reading its threshold, zero filter and vector matching | `M.TestAContainerApproachingItsMemoryLimitTriggersAnAlert.*`, `M.TestAContainerWithNoMemoryLimitRaisesNoNearLimitAlert.*`, and their discriminators | No |
| `container_health_dashboards`, `all_panels`, `panel_targets`, `reads`, `memory_panels`, `memory_panel_offences` | Reading the "Container health" dashboard JSON | `M.TestTheContainerHealthDashboardShowsEachLimit.*` and its discriminators | No. `test_ci_configuration.py`'s `dashboard_provider_entries` reads provider files, not dashboards. |
| `service_block`, `GOOD_COMMENT`, `rules_config`, `RULE_EXPR`, `dashboard_config`, `TestTheseChecksDiscriminate.write`, `.rules_fixture`, `.dashboard_fixture` | Fixture stack definitions built from scratch | `M.TestTheseChecksDiscriminate.*` | Analogue only: `C.TestTheseAssertionsAreARealReadOfTheFile.compose_fixture` builds a rules-only fixture. It is not reusable for service blocks with raw comments. |

**Disposition (apply, 2026-11-30): every entry above is kept local.** Reason: AGENTS.md records that no suite has a shared test arrangement, and creating one is a testing-strategy decision outside this change (`share-the-static-suites-test-arrangement` in `docs/backlog/` is the change that would make it). The two entries restated from test modules stay restated, not imported, by the same rule.

## Baseline

- **Before:** full suite, `python3 -m unittest discover --start-directory .github/tests` from the repository root, at `da9ddb4`. That commit is the plan commit `45002a9` plus task 1.1's backlog commit. Result: **1773 tests, OK**, in 36.4 s.
- **After adding this module:** **1816 tests** (1773 + 43), 16 failures, all in `M`: the 15 committed-file tests listed in the task table above, one of which fails two subtests. Every pre-existing test still passes, including the suite-wide self-checks over every module in `.github/tests` (imports, network, citation form, retired requirement names).
- **Incidental exposure, recorded:** the first run's `assertIn` failure in `test_the_stack_cites_the_requirement_its_limits_are_sized_under` printed the beginning of `platform/docker-compose.yml`'s services section (Traefik's command flags). Failure messages also named the existing alert rules and the dashboard panel title. Every assertion had already been written by then, and none was changed in response. That test now uses `assertTrue` with a message that names only the missing citation.
