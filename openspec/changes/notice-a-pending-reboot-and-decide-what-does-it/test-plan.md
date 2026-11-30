# Test plan

This change derives its tests in two passes (design.md D5). Each pass has a top-level section of its own; the second appends one below the first rather than replacing it.

# Derivation 1: `iac-host-configuration` (PR 1)

Derived on 2026-11-30 from `specs/iac-host-configuration/spec.md` at commit `6e36301`, the commit holding the approved plan, by an author who read no implementation of the behaviour under test. Every delta in that file is `ADDED`. `specs/iac-platform-services/spec.md` (*A Pending Host Reboot Is Alerted On*) is out of scope for this pass and is left to the second derivation.

## How to run what this pass wrote

Molecule, from the role directory named, one scenario at a time (`test --all` is memory-killed locally). A scenario is the smallest unit the runner selects; a scenario has asserted something only when its DETAILS block shows `verify: Executed: Successful`.

- `cd ansible/roles/host_metrics && ../../scripts/run-molecule test -s default`
- `cd ansible/roles/hardening && ../../scripts/run-molecule test -s absent-reboot-policy`
- `cd ansible/roles/hardening && ../../scripts/run-molecule test -s automatic-reboot`
- `cd ansible/roles/hardening && ../../scripts/run-molecule test -s no-automatic-reboot`
- `cd ansible/roles/hardening && ../../scripts/run-molecule test -s reboot-metric`

Static, from the repository root. Discovery is required, because `.github/tests` is not a package:

- whole module: `python3 -m unittest discover --start-directory .github/tests -p test_a_pending_reboot_is_noticed.py`
- one test: append `-k <Class>.<test_method>`, e.g. `-k TestTheEnvironmentsDeclareTheirRebootPolicies.test_the_committed_environments_declare_their_policies`

## What each task must make pass

- **1.1** — Molecule `host_metrics/default`.
- **1.2** — `test_a_pending_reboot_is_noticed`: `TestTheMetricsDirectoryIsCreatedBeforeItsWriter.test_the_baseline_playbook_runs_host_metrics_before_hardening`. Also the existing `test_every_role_has_a_mock_roles_entry.TestEveryRoleHasAMockRolesEntry.test_every_role_is_mocked`, red since this pass created `ansible/roles/host_metrics/` (see *Existing tests this pass affects*).
- **2.1** — Molecule `hardening/absent-reboot-policy`; `TestTheRebootPolicyHasNoDefault.test_the_hardening_role_gives_the_policy_no_default`; and the existing `hardening/default` and `hardening/absent-ssh-cidrs`, which need the new inputs (see below).
- **2.2** — Molecule `hardening/automatic-reboot` and `hardening/no-automatic-reboot` (the policy half of its verify).
- **2.3** — `TestTheEnvironmentsDeclareTheirRebootPolicies.test_the_committed_environments_declare_their_policies` and `.test_staging_reboots_at_the_time_the_alert_threshold_assumes`.
- **3.1 / 3.2** — Molecule `hardening/reboot-metric` and `hardening/no-automatic-reboot` (the metric half of its verify, and its idempotence step).
- **2.4, 3.3** (READMEs, runbook) — no test was derived; see *Deliberately untested*.

## Scenario coverage

Fourteen `#### Scenario:` blocks in the delta; fourteen accounted for below, all covered.

| # | Requirement | Scenario | Covered by |
|---|---|---|---|
| 1 | Unattended Security Updates Run Under a Declared Reboot Policy | An environment declaring automatic reboots reboots in its window | Molecule `hardening/automatic-reboot` |
| 2 | same | An environment declaring no automatic reboots never reboots itself | Molecule `hardening/no-automatic-reboot` |
| 3 | same | Updates are enabled whatever the image shipped | Molecule `hardening/automatic-reboot` (installed but disabled, by its prepare.yml) and `hardening/no-automatic-reboot` (not installed, by its prepare.yml) |
| 4 | same | An absent reboot policy is reported by name | Molecule `hardening/absent-reboot-policy`; static `TestTheRebootPolicyHasNoDefault.test_the_hardening_role_gives_the_policy_no_default` |
| 5 | same | This repository's environments declare their policies | static `TestTheEnvironmentsDeclareTheirRebootPolicies.test_the_committed_environments_declare_their_policies`, `.test_staging_reboots_at_the_time_the_alert_threshold_assumes` |
| 6 | Host Units Write Metrics Into One Shared Directory on the Root Disk | The directory exists after a converge | Molecule `host_metrics/default` |
| 7 | same | The directory does not depend on the data volume | Molecule `hardening/reboot-metric` (first section of verify.yml; and `host_metrics/default`'s root-filesystem assertion) |
| 8 | A Pending Reboot Is Published as a Host Metric | A reboot becoming pending is published | Molecule `hardening/reboot-metric` |
| 9 | same | The first observation is kept while the reboot stays pending | Molecule `hardening/reboot-metric` |
| 10 | same | A reboot clears it | Molecule `hardening/reboot-metric` (last section: `docker restart` of the instance stands in for a reboot) |
| 11 | same | A converge on a host already pending publishes it | Molecule `hardening/no-automatic-reboot` (marker created by prepare.yml) |
| 12 | same | A converge corrects a metric the event trigger missed | Molecule `hardening/reboot-metric` |
| 13 | same | A converge that changes nothing reports no change | Molecule `hardening/reboot-metric` (idempotence step and an explicit re-converge in verify) and `hardening/no-automatic-reboot` (idempotence step, pending state) |
| 14 | same | A converge rewrites a metric not written since the last boot | Molecule `hardening/reboot-metric` |

Requirement text beyond its scenarios that this pass also asserts: "Ansible SHALL create it ... before any role that writes into it" — static `TestTheMetricsDirectoryIsCreatedBeforeItsWriter.test_the_baseline_playbook_runs_host_metrics_before_hardening`; "The declaration has no default" — static `TestTheRebootPolicyHasNoDefault`.

## Assertion classification

Each file also carries its classification beside the assertion it describes. Summary:

**Specified** (trace to the delta's SHALL text or a scenario):

- the policy refuses by an explicit check naming the input, with no undefined-variable error, and changes nothing on the host (no `ufw`, no drop-in, no writer script) — `absent-reboot-policy`, case `no-policy`;
- effective apt configuration `Unattended-Upgrade::Automatic-Reboot` `true` and `Automatic-Reboot-Time` equal to the declared `04:17` — `automatic-reboot`;
- effective `Automatic-Reboot` `false`, and the drop-in itself stating it (the explicit-rather-than-default clause; the package default is already off, so only the file can show it) — `no-automatic-reboot`;
- `unattended-upgrades` installed, and enabled, from both a disabled and an absent start — `automatic-reboot`, `no-automatic-reboot`;
- staging declares the boolean `true` and an `HH:MM` time; production declares the boolean `false` — static;
- the metrics directory exists, owned by root, readable and traversable by others, on the root filesystem, with no data volume mounted, and its file present — `host_metrics/default`, `reboot-metric`;
- the metric file is readable by others; publishes `0` with no marker; `1` with a first-seen time inside the window the marker was created in, without a converge; first-seen unchanged across a marker rewrite; `1` after a converge on a host already pending; `1` after a converge over a stale `0`, reporting a change; no change on a converge over a correct file written since boot (file untouched); a rewrite with a change over a matching file older than boot; `0`, no first-seen, written since the restart, after an instance restart — `reboot-metric`, `no-automatic-reboot`;
- `host_metrics` runs before `hardening` in `host-baseline.yml`; no default for `hardening_automatic_reboot` — static.

**Derived** (trace to design.md or tasks.md, or to a judgment of this author):

- every name: `hardening_automatic_reboot`, `hardening_automatic_reboot_time`, `host_metrics`, `/var/lib/host-metrics`, `reboot-required.prom`, `host_reboot_required`, `host_reboot_required_first_seen_timestamp_seconds`, `host-reboot-required-metric.service`, `/etc/apt/apt.conf.d/52unattended-upgrades-local` (D1–D3);
- the time-related refusals: `no-time` and `malformed-time` cases in `absent-reboot-policy` (D1); `hardening_automatic_reboot_time` having no default (D1);
- the refusal message naming `ansible/inventory/group_vars/` (the spec requires saying how to supply it; this directory as the answer is tasks.md 2.3);
- `APT::Periodic::Unattended-Upgrade` and `APT::Periodic::Update-Package-Lists` as the observable form of "enabled" (D1);
- `Automatic-Reboot-WithUsers "true"` when reboots are on (D1);
- the drop-in carrying the time itself, and carrying no time when reboots are off (D1, tasks.md 2.2);
- directory group root and mode exactly `0755` (D2); file mode exactly `0644` (D3); no first-seen sample while `0` (D3);
- a service activation rewrites a file whose content was already correct (D3's always-replace mode);
- first-seen kept across the correcting converge (consistent with scenario 9; the spec does not state it for a converge);
- a second converge after a correcting rewrite reports unchanged (tasks.md 3.2);
- no non-`.prom` file left in the directory, as the observable form of "atomically";
- staging's time is exactly `03:00` (D1, D4);
- `host_metrics/default/prepare.yml` pre-creating the directory with the wrong owner and mode, so a role that does not state owner and mode fails.

**Deliberately untested**, with reason:

- `APT::Periodic::Enable`. The pinned Molecule image ships `/etc/apt/apt.conf.d/docker-disable-periodic-update` setting `APT::Periodic::Enable "0"` (observed 2026-11-30), which disables every periodic apt job however the two switches above are set. No artifact says whether `hardening` must override it, and Ubuntu's server image does not ship that file, so asserting it would invent a requirement. Recorded as an unresolved question below.
- That a security update actually installs, and that `unattended-upgrades` actually reboots at the stated time. Neither is observable in a container in a test's lifetime; tasks.md 6.3 observes the second on staging.
- The `.path` unit missing a marker on a running host (design.md D4's residual). Stated, not specified.
- `# HELP`/`# TYPE` consistency of the writer's file. Part of the platform contract the requirement cites, but with only one writer of these names there is nothing to be inconsistent with; a static read of the script would read implementation.
- `ansible/roles/host_metrics/README.md` (tasks.md 1.1), `ansible/roles/hardening/README.md` (2.4), `docs/runbook-reboot.md` (3.3). Documentation with no delta scenario; the existing markdown-prose test reads them once they exist.

## Interface assumptions and unresolved project questions

1. **The writer task's register name.** `hardening/reboot-metric` reads `hardening_reboot_metric_converge` — the registered result of the `hardening` task that runs `/usr/local/bin/host-reboot-required-metric --converge`. "The converge SHALL report a change / no change" is about that task, and a register is the only channel through which a play can see one task of an included role. No artifact names it; the implementer should register under this name, or report the different name so the scenario is corrected as a derived-assertion change. Depends on it: scenarios 12, 13 (the explicit half), 14.
2. **Variable names** `hardening_automatic_reboot` and `hardening_automatic_reboot_time` are design.md D1's; every new `hardening` scenario and the static module depend on them.
3. **Restart as reboot.** Scenario 10 runs `docker restart <instance>` delegated to the Molecule controller. Assumes the `docker` CLI is on the controller (true locally; assumed for the CI runner, which runs the docker driver). Inside the container `/proc/stat`'s `btime` is the host's boot time, not the restart's, so the restart exercises the boot activation and the cleared `/run`, while scenario 14 exercises the btime comparison separately.
4. **`APT::Periodic::Enable`** — see *Deliberately untested*. Should `hardening` neutralise a disabling `APT::Periodic::Enable "0"` as part of "enabled whatever the image shipped"? Assumption taken: no. No test depends on it.
5. **Stack skill.** The library's `ansible` skill was loaded for the Molecule tests. Its `python` skill exists and was not loaded for the static module; the module follows the idiom of the modules beside it.

The project's conventions state that no suite has a shared test arrangement, so no question is raised about one.

## Obsolete tests

Not applicable: every delta in `specs/iac-host-configuration/spec.md` is `ADDED`, so no existing behaviour is superseded and no existing test is a candidate for deletion.

## Existing tests this pass affects

None is obsolete and none was edited. Each of these needs implementation work, not a change to what it asserts:

- `ansible/roles/hardening/molecule/default` and `ansible/roles/hardening/molecule/absent-ssh-cidrs` will fail once the policy is required: neither declares it. tasks.md 2.1 and 3.1 have the implementer add `hardening_automatic_reboot` (and a time if `true`) to both converges, and `host_metrics` before `hardening` in `default`'s. `absent-ssh-cidrs` must still fail on `hardening_ssh_allowed_cidrs`, so it needs the policy supplied, not omitted.
- `test_every_role_has_a_mock_roles_entry.TestEveryRoleHasAMockRolesEntry.test_every_role_is_mocked` is **red now**, because this pass created `ansible/roles/host_metrics/molecule/` and so made `host_metrics` a role directory with no `.ansible-lint` `mock_roles` entry. Task 1.1 adds it.
- `test_ci_configuration.TestRequiredRoleInputsAreAssertedBeforeTheRoleActs` reads the `that:` of `hardening`'s first task for the `hardening_ssh_allowed_cidrs` limbs. If the policy assertion becomes a separate first task, `test_the_assertion_carries_every_limb` goes red; keep the SSH limbs in the first task.
- Because `ansible/roles/host_metrics/` now exists with no `tasks/`, Ansible resolves it as an empty role, so the new `hardening` scenarios converge before 1.1 and fail at `verify` instead of at `syntax`.

## Missing shared arrangement

This repository's conventions state that no suite has a shared test arrangement, so every entry below was declared in the file that uses it and there is no home in a shared arrangement to propose. No near-miss exists in a shared arrangement, there being none.

- **`_TolerantLoader`, `load_yaml`, `ROOT`, `write`, `_FixtureTree`** — declared in `.github/tests/test_a_pending_reboot_is_noticed.py`. Stand in for: a YAML reader tolerant of Ansible's `!vault` tag, the repository root, a fixture-tree writer and a temporary-tree test base. Used by every test in that module (`-p test_a_pending_reboot_is_noticed.py`). Found in test modules: `ROOT` and `load_yaml` in `test_ci_configuration.py`; a vault-tolerant group_vars read in `test_the_hosts_own_name_is_set_by_the_converge.py` (`group_vars_defining`). Proposed home: none (no shared arrangement). **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **`baseline_role_order`, `_roles_named_by`** — declared in the same module. Stand in for: the order in which `ansible/playbooks/host-baseline.yml` runs roles. Used by `TestTheMetricsDirectoryIsCreatedBeforeItsWriter.*` and `TestTheRoleOrderCheckDiscriminates.*`. Found in a test module: `test_the_hosts_own_name_is_set_by_the_converge.py` (`role_names_in_play`, `baseline_role_order`), which reads `roles:` only; this one also reads `include_role`/`import_role` tasks and section order. Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **The four "Read the metric ..." tasks** — written out in full at each of ten points in `ansible/roles/hardening/molecule/reboot-metric/verify.yml`. Stand in for: a reader of `/var/lib/host-metrics/reboot-required.prom` (value, first-seen, mtime, mode). Used by Molecule `hardening/reboot-metric`. Not found elsewhere. Inlined rather than an included scenario file because a scenario-local include is a controller-side read `test_ci_configuration.TestNoScenarioReadsAPathTheSuiteIsNoLongerTriggeredBy` would need an edit to permit. Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **The block/rescue outcome recorder** — declared in `ansible/roles/hardening/molecule/absent-reboot-policy/converge.yml`. Stands in for: a channel from a refusing converge to verify. Used by Molecule `hardening/absent-reboot-policy`. Found in test modules: `ansible/roles/hardening/molecule/absent-ssh-cidrs/converge.yml` and `ansible/roles/deploy_user/molecule/ghcr-credential-rejected/converge.yml`. Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **Host-state fixtures** — `ansible/roles/hardening/molecule/automatic-reboot/prepare.yml` (unattended-upgrades installed, `20auto-upgrades` disabling it), `ansible/roles/hardening/molecule/no-automatic-reboot/prepare.yml` (package purged; `/run/reboot-required` created), `ansible/roles/host_metrics/molecule/default/prepare.yml` (directory pre-created as `nobody`, `0700`). Stand in for: hosts as an image or an earlier run left them. Used by those scenarios. Not found elsewhere. Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **Platform definitions** — the five new `molecule.yml` files. Stand in for: a systemd Ubuntu host. Found in every existing scenario's `molecule.yml` (copied from `ansible/roles/hardening/molecule/default/molecule.yml`, same digest and namespacing). Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).

## Baseline

Taken before any test was written, 2026-11-30, at `6e36301`:

- **Static, full**: `python3 -m unittest discover --start-directory .github/tests` — 1836 tests, OK.
- **Molecule, scoped** to the role this pass adds scenarios to: `hardening/default` — exit 0, `verify: Executed: Successful`. `hardening/absent-ssh-cidrs` was not run; neither it nor `default` was touched.

After this pass:

- **Static, full**: 1859 tests, 4 failures. Three are this pass's, red at authoring on the property each asserts (state 1 — the committed files were read and lack it): `test_the_committed_environments_declare_their_policies` (neither environment declares a policy), `test_staging_reboots_at_the_time_the_alert_threshold_assumes` (no time), `test_the_baseline_playbook_runs_host_metrics_before_hardening` (playbook does not run `host_metrics`). The fourth is the existing `test_every_role_is_mocked`, explained above. `test_the_hardening_role_gives_the_policy_no_default` passes at authoring, because the defaults file does not define the inputs yet; its discriminators (`TestTheNoDefaultCheckDiscriminates`) show it fails on a defaulted flag or time. Every discriminator class passes.
- **Molecule**: `host_metrics/default` — exit 2, `verify: Executed: Failed` at the owner assertion (the empty role leaves prepare.yml's `nobody` owner). `hardening/automatic-reboot` — exit 2, `verify: Executed: Failed`: `APT::Periodic::Unattended-Upgrade` and `Update-Package-Lists` effectively `0`, `Automatic-Reboot`, `-Time`, `-WithUsers` unset. `hardening/absent-reboot-policy` — exit 2, `verify: Executed: Failed`: all three cases converged instead of refusing. `hardening/no-automatic-reboot` — exit 2, `verify: Executed: Failed` at its first assertion: `unattended-upgrades` not installed (prepare.yml purged it and nothing reinstalled it). `hardening/reboot-metric` — exit 2, `verify: Executed: Failed` after its starting-state guards passed (no marker, no data volume mounted), at `findmnt` on `/var/lib/host-metrics`, which does not exist: the target is absent, so none of its metric assertions has executed yet and their quality is unverified until the writer exists. In every scenario `converge` and (where sequenced) `idempotence` succeeded only because `host_metrics` is an empty role and `hardening` ignores the new inputs. No instance was left running (`docker ps -a` checked after the runs).

# Derivation 2: iac-platform-services (PR 2)

Derived on 2026-11-30 from `specs/iac-platform-services/spec.md` (*A Pending Host Reboot Is Alerted On*) at commit `ac99d4a`, after PR 1 merged and before any of tasks.md group 5 was implemented, by an author who read no implementation of the behaviour under test. The delta is `ADDED`. Derivation 1 above is not altered by this pass, and none of its tests was touched.

The dispatch named `platform/docker-compose.yml` as a convention file. It was **not read**: it is the file this requirement's implementation edits, so reading it would be reading the implementation under test. Its structure (node-exporter found by image, inline `configs.prometheus_rules.content`, Compose's `$$` escaping) was taken from existing tests instead — `test_basis_api_durable_store.py` and `test_the_container_alert_names_a_container.py`.

## How to run what this pass wrote

From the repository root:

- whole module: `python3 -m unittest discover --start-directory .github/tests -p test_a_pending_reboot_is_alerted_on.py`
- one test: append `-k <Class>.<test_method>`, e.g. `-k TestAPendingHostRebootIsAlertedOn.test_node_exporter_collects_the_host_units_directory`

## What each task must make pass

All in `.github/tests/test_a_pending_reboot_is_alerted_on.py`:

- **5.1**: `TestAPendingHostRebootIsAlertedOn.test_node_exporter_collects_the_host_units_directory` and `TestAPendingHostRebootIsAlertedOn.test_the_unreadable_rule_describes_both_directories`.
- **5.2**: `TestAPendingHostRebootIsAlertedOn.test_a_reboot_pending_beyond_thirty_hours_is_alerted_on`, `.test_a_missing_metric_is_alerted_on`, `.test_a_metric_not_written_since_boot_is_alerted_on`, `.test_the_three_rules_are_warnings`, and `.test_the_procedure_the_alert_names_exists`, which already passes because PR 1 committed the runbook.
- **5.1 and 5.2**: every test in `TestThePendingRebootChecksDiscriminate` must stay green.
- **5.2's `promtool check rules`**: no test was derived. `promtool` is not installed here, and the suite may not spawn a binary. It is still worth running locally if available. A `promtool test rules` file with input series would be the only behavioural evidence before tasks.md 6.2, covering 29h vs 31h, absent metric, and mtime before boot. Placing one would need a home and a runner that the project's conventions do not give, so this is a suggestion, not a test.

## Scenario coverage

Five `#### Scenario:` blocks in the delta, and all five are accounted for below. Four are fully covered. One is covered only in part (scenario 5).

| # | Scenario | Covered by |
|---|---|---|
| 1 | A reboot pending too long raises an alert | `test_a_reboot_pending_beyond_thirty_hours_is_alerted_on`; `test_the_procedure_the_alert_names_exists` |
| 2 | A reboot pending briefly raises nothing | `test_a_reboot_pending_beyond_thirty_hours_is_alerted_on`. The threshold is exactly 30 h on the first observation's age, and pending is joined to the age with `and` |
| 3 | A missing pending-reboot metric raises an alert | `test_a_missing_metric_is_alerted_on` |
| 4 | A metric not written since the last boot raises an alert | `test_a_metric_not_written_since_boot_is_alerted_on` |
| 5 | Collection attaches no monitoring service to the application network | `test_node_exporter_collects_the_host_units_directory`, **in part**: see *Deliberately untested* |

Requirement text beyond its scenarios that this pass also asserts: "alongside the application metrics directories". The application textfile flag must still be present, checked in `test_node_exporter_collects_the_host_units_directory`.

## Assertion classification

Each test's docstring carries its classification too.

**Specified:**

- node-exporter reads the host-units directory through a textfile-collector flag under a read-only `/` mount's target. The application directories are still collected. No mount other than `/` reaches the host-units directory. node-exporter is not on `platform_edge`.
- the pending alert requires the pending metric to be `1`, joined with `and` (not `or`/`unless`) to the age of the *first observation* (`time() - <first-seen>`), compared with `>`/`>=` against exactly 30 hours. Scenarios 1 and 2.
- ~~the pending alert's annotations name a host through a label template~~ (superseded by the 2026-11-30 amendment below), and point to the operator procedure.
- the absent rule and the not-written rule each wait a non-zero, sustained period ("for a sustained period"). Their exact lengths are derived.
- the not-written rule compares the file's mtime *below* the boot time.

**Derived** (design.md D2–D4, D6, tasks.md 5.1–5.2, or this author's judgement):

- every name: `HostRebootPending`, `HostRebootMetricAbsent`, `HostRebootMetricNotWrittenSinceBoot`, `host_reboot_required`, `host_reboot_required_first_seen_timestamp_seconds`, `node_textfile_mtime_seconds`, `node_boot_time_seconds`, `/var/lib/host-metrics`, the flag spelling, `docs/runbook-reboot.md`.
- the exact expressions' shape: `absent(host_reboot_required)` as the whole expression; `on()` or `ignoring(file)` on the mtime comparison. Without one of them the two sides never match and the rule can never fire, so this is grounded in correctness, but the form is D4's.
- `for: 30m` on the absent rule and `for: 15m` on the not-written rule. Equivalent spellings such as `900s` are accepted.
- the `file` matcher selects `/host/root/var/lib/host-metrics/reboot-required.prom`, the label form D4 verified against v1.13.1. Prometheus regex matchers are anchored, so it is evaluated with `re.fullmatch`. It must not select an application's file or a sibling file in the host-units directory (`image-prune.prom` stands in for a later writer).
- severity `warning` on all three.
- the absent rule and the not-written rule carry a non-empty annotation. The spec's "stating that pending reboots are not being observed" and "stating that the writer did not run at boot" are read only as *an annotation exists*. The wording is deliberately not asserted, because any string match would invent the text.
- `TextfileMetricsUnreadable`'s annotations name `var/lib/host-metrics` and still name `mnt/main/applications` (D2, tasks.md 5.1).
- `docs/runbook-reboot.md` exists.

**Deliberately untested**, with reason:

- **"No new mount and no new network"** beyond the host-units directory. A static read has no baseline to compare against without pinning a snapshot of node-exporter's current mounts and networks. Taking that snapshot would mean reading the implementation file, and the pin would go stale with any later legitimate change. What is asserted: no mount other than `/` reaches the directory, and node-exporter is not on the application network. An unrelated extra mount or network added in this change is left to `build` review of the diff.
- **That the rules evaluate as described**: firing after 30 h, silence before, `absent()` per host. This needs a Prometheus evaluation. See `promtool` above, and tasks.md 6.2.
- **Which channel the three alerts reach.** The amended scenario names "that host's own stack's alert channel". That channel is the stack's Slack webhook, a per-Environment secret that no static read can see. The static half, that no child route diverts the three rules from the root receiver, is asserted since the amendment (see below).
- **The pending rule's `for:`.** D4 gives none, and the scenarios fix none.

## Interface assumptions and unresolved project questions

1. **Superseded by the 2026-11-30 amendment below; kept for the record.** **Which label names the host.** The spec says the alert names the host. D4 says the summary does, but no artifact says through which label. Each host's Prometheus scrapes only its own node-exporter, so `$labels.instance` may name the scrape target rather than the host. **Assumption taken:** any `$labels.<x>`, `$externalLabels.<x>`, `.Labels.<x>` or `.ExternalLabels.<x>` template in the rule's annotations satisfies the check. The implementer should use whatever label actually carries the host's name in this stack. Depends on it: `test_a_reboot_pending_beyond_thirty_hours_is_alerted_on`, and `test_annotations_naming_no_host_are_reported`.
2. **Threshold spelling.** The check accepts a number or a product of numbers (`30 * 3600`, `108000`). It does not accept a PromQL duration literal or a division. If the implementer writes either, the check reports it. That would be a derived-assertion question, not a defect in the rule. Depends on it: the same test.
3. **Stack skill.** The library's `python` skill was loaded. `ruff` is not installed here, so the module was checked only by running it.

The project's conventions state that no suite has a shared test arrangement, so no question is raised about one.

## Obsolete tests

Not applicable: the delta in `specs/iac-platform-services/spec.md` is `ADDED`, so no existing behaviour is superseded and no existing test is a candidate for deletion.

## Existing tests this pass affects

None was edited and none is obsolete. Two existing checks bear on the files group 5 edits, and both are expected to stay green:

- `test_basis_api_durable_store.TestABackedUpStoresBackupAgeIsAlertedOn.test_node_exporter_collects_the_application_metrics_directories` accepts the application flag among *any* textfile flags, so a second flag does not break it.
- `test_basis_api_durable_store.TestABackedUpStoresBackupAgeIsAlertedOn.test_the_four_rules_say_what_the_requirement_says` reads `TextfileMetricsUnreadable`'s expression only, so widening its annotations does not break it.

The suite's committed-file sweeps (citation form, retired requirement names, import and process constraints) read only tracked files. They read the new module only once it is committed. It was written to satisfy them: it cites a requirement by spec path and name, names no change directory, and imports only `re`, `shutil`, `tempfile`, `unittest`, `pathlib` and `yaml`.

## Missing shared arrangement

This repository's conventions state that no suite has a shared test arrangement. So every entry below was declared in the file that uses it, and there is no home in a shared arrangement to propose. No near-miss exists in a shared arrangement, because there is none.

- **`ROOT`, `read_required`, `compose_document`, `node_exporter_service`, `service_command`, `service_mounts`, `service_networks`**, declared in `.github/tests/test_a_pending_reboot_is_alerted_on.py`.
  - Stand in for: a reader of `platform/docker-compose.yml` and its node-exporter service.
  - Used by: every test in the module (`-p test_a_pending_reboot_is_alerted_on.py`).
  - Found in a test module: `test_basis_api_durable_store.py`, from which they are restated.
  - Proposed home: none (no shared arrangement). **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **`alerting_rules`**, declared in the same module.
  - Stands in for: the inline `prometheus_rules` content as Prometheus loads it.
  - Used by: every rule test and discriminator.
  - Found in test modules: `test_basis_api_durable_store.py` (`alerting_rules`, without the `$$` unescaping) and `test_the_container_alert_names_a_container.py` (`rules_content`, whose `$$` unescaping is combined here).
  - Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **`_expr`, `_word`, `_annotations`, `duration_seconds`, `_product`, `_promql_string`, `file_matchers`, `matcher_selects`**, declared in the same module.
  - Stand in for: a text-level reader of PromQL expressions, durations and label matchers.
  - Used by: the rule checks.
  - Found in a test module: `_expr` and `_word` in `test_basis_api_durable_store.py`, and duration helpers in `test_certificate_expiry_alerting.py` and `test_the_container_alert_names_a_container.py` (different shape). The rest were not found elsewhere.
  - Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).
- **`TestThePendingRebootChecksDiscriminate.GOOD_RULES`, `GOOD_COMMAND`, `_compose`, `_rules_with`, `_rules_without`**, declared in the same module.
  - Stand in for: a minimal platform stack built to satisfy every check, which each discriminator then falsifies on one property.
  - Used by: `TestThePendingRebootChecksDiscriminate.*`.
  - Found in a test module: the same pattern in `test_basis_api_durable_store.TestThePlatformChecksDiscriminate`.
  - Proposed home: none. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*).

## Baseline

Taken before any test was written, 2026-11-30, at `ac99d4a`:

- **Static, full**: `python3 -m unittest discover --start-directory .github/tests` gave 1897 tests, OK.

After this pass, full suite: 1937 tests (40 new), 6 failures, every one this module's and every one red at authoring on the property it asserts. This is state 1: the committed file was read and lacks the property.

- `test_node_exporter_collects_the_host_units_directory`: the only textfile flag is `/host/root/mnt/main/applications/*/metrics`.
- `test_a_reboot_pending_beyond_thirty_hours_is_alerted_on`, `test_a_missing_metric_is_alerted_on`, `test_a_metric_not_written_since_boot_is_alerted_on` and `test_the_three_rules_are_warnings`: no rule of those names.
- `test_the_unreadable_rule_describes_both_directories`: the annotations do not name `/var/lib/host-metrics`. They already name the application directories, so that half is not reported.

`test_the_procedure_the_alert_names_exists` passes at authoring because PR 1 committed the runbook. Its discriminator, `test_an_absent_runbook_is_reported`, shows that it fails on a tree without it. All 33 discriminators pass, and each of the six red checks has at least one discriminator that fails it on fixture material.

## Amended after derivation

- 2026-11-30, during `build`, by operator decision: the delta scenario *A reboot pending too long raises an alert* read "naming the host". It now reads "through that host's own stack's alert channel, which identifies the host". No label available to the rule carries the host's name (design.md D4). Correspondingly, `pending_rule_offences` no longer requires a label template in `HostRebootPending`'s annotations, and its discriminator `test_annotations_naming_no_host_are_reported`, which tested only that check, is removed. No other assertion changed.
- In the same amendment, after `build` review: `test_a_pending_reboot_is_alerted_on.py` gains `routing_offences`, declared locally after `test_basis_api_durable_store.routing_offences`. It checks that no child route sends `HostRebootPending`, `HostRebootMetricAbsent` or `HostRebootMetricNotWrittenSinceBoot` to a receiver other than the root one. It is asserted on the committed file by `TestThePendingRebootAlertsReachTheStacksChannel`, and its discriminators are in `TestTheRoutingCheckDiscriminates`: a diverting route is reported, and a route to the root receiver is not. Its helpers `_alertmanager_document` and `_route_names_alert` are local. **Disposition: kept** — no suite has a shared test arrangement (AGENTS.md, *Testing*). The test docstring's "naming the host" is dropped. That is not an assertion change.
