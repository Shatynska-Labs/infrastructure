# Tasks

Tests are derived in two passes (design D5). The first, before group 1, covers the three `iac-host-configuration` requirements. The second, before group 5, covers *A Pending Host Reboot Is Alerted On*. Groups 1–4 ship as PR 1, and group 5 as PR 2.

## 1. Host-units metrics directory (PR 1)

- [x] 1.1 Add role `ansible/roles/host_metrics` creating `/var/lib/host-metrics` (root, `0755`), with a README stating the writer contract (atomic write, `0644`, consistent or absent `# HELP`/`# TYPE`) and citing *Host Units Write Metrics Into One Shared Directory on the Root Disk* in `openspec/specs/iac-host-configuration/spec.md`. Add a Molecule `default` scenario asserting owner, mode and presence. Verify with `ansible/scripts/run-molecule test -s default` showing `verify: Executed: Successful`.
- [x] 1.2 Add `host_metrics` to `ansible/playbooks/host-baseline.yml` before `hardening`, with a comment giving the reason. Verify with the `.github/tests` ordering assertion and `ansible-playbook --syntax-check`.

## 2. Reboot policy in `hardening` (PR 1)

- [x] 2.1 Assert `hardening_automatic_reboot` (boolean) and, when true, `hardening_automatic_reboot_time` (`HH:MM`) in the role's first-task position, before anything changes. Declare both inputs in every existing `hardening` scenario (`default`, `absent-ssh-cidrs`), so that their refusals still reach the input each one is about. Add a Molecule scenario with no policy declared, expecting the refusal naming the input and an unchanged host. Verify each scenario's `verify` ran.
- [x] 2.2 Ensure `unattended-upgrades` is installed and enabled (`20auto-upgrades`), within `hardening_apt_cache_valid_time`'s bound. Write `/etc/apt/apt.conf.d/52unattended-upgrades-local` per design D1, with `Automatic-Reboot` explicit in both branches. Extend `molecule/default` to converge with automatic reboot at a stated time and assert the file's content. Add a scenario with `false` asserting `Automatic-Reboot "false"` and no reboot time. Verify each scenario's `verify` ran.
  - Done differently from this text: `molecule/default` still converges with `false`. The automatic-reboot assertions live in the derived `hardening/automatic-reboot` scenario, which test-plan.md maps to this task, and the `false` arm is `hardening/no-automatic-reboot`.
- [x] 2.3 Declare the policy in `ansible/inventory/group_vars/staging.yml` (`true`, `"03:00"`, with a comment citing design D4's 30-hour threshold) and `production.yml` (`false`, with a comment pointing to `docs/runbook-reboot.md`). Verify with `.github/tests` reading both files.
- [x] 2.4 Update `ansible/roles/hardening/README.md` (variables table, an unattended upgrades section). Verify with the docs prose tests in `.github/tests`.

## 3. Pending-reboot writer in `hardening` (PR 1)

- [x] 3.1 Install `/usr/local/bin/host-reboot-required-metric`, `host-reboot-required-metric.service` (oneshot, `After=time-sync.target`, `WantedBy=multi-user.target`) and `.path` (`PathChanged=/run/reboot-required`), enabled. Boot and path activations run the script with no argument, and it always replaces the file. Every converge runs it with `--converge` and reports `changed` only when it replaced the file (design D3: content differs, or the file predates boot). Every `hardening` scenario's converge runs `host_metrics` before `hardening`, so the directory exists as on a real host. Verify with `ansible/scripts/run-molecule test -s default`, idempotence included.
- [x] 3.2 Molecule `verify`:
  - with no marker, the file reads `host_reboot_required 0`;
  - after creating `/run/reboot-required`, the file reads `1` with a first-seen timestamp, with no converge in between;
  - after rewriting the marker, the timestamp is unchanged;
  - after overwriting the file with `0` while the marker is present, a `--converge` run reads `1` again and reports changed;
  - with a correct file whose modification time is set before boot (`touch -d`), a `--converge` run rewrites it and reports changed, and a second run reports unchanged;
  - starting the service with the file already correct still advances its modification time;
  - the file is mode `0644`, and no non-`.prom` temporary file remains.

  Add a scenario whose `prepare` creates the marker before the first converge and asserts `1` afterwards. Verify that each `verify` ran.
- [x] 3.3 Write `docs/runbook-reboot.md` per design D6: commands, a verification step, staging's window, and what a staging alert means. Verify that the commands match the hosts' SSH aliases and key paths used in `docs/runbook-rebuild.md`.

## 4. Verify and ship PR 1

- [x] 4.1 Run `openspec validate --all --strict`, `python3 -m unittest discover --start-directory .github/tests`, and `pre-commit run --all-files` with the Galaxy role installed in this tree. Run Molecule for `host_metrics` and every `hardening` scenario individually. Record the outcomes here. The suite holds no platform-half tests yet (D5).
  - 2026-11-30, at the implementation commit:
    - `python3 -m unittest discover --start-directory .github/tests`: 1859 tests, OK.
    - `pre-commit run --all-files`, with the Galaxy role installed in this tree: every hook passed.
    - `openspec validate --all`: 12 passed, 0 failed. This is the form `pr-validation.yml` runs. `openspec validate notice-a-pending-reboot-and-decide-what-does-it --strict` is valid. `--all --strict` fails on 9 main specs, with no change of this one among them; that is pre-existing and not the required check.
    - `openspec validate --archived`: passes.
    - Molecule, each scenario run individually through `ansible/scripts/run-molecule test -s <name>`, all exit 0 with `verify: Executed: Successful` in DETAILS: `host_metrics/default`; `hardening/absent-reboot-policy`, `automatic-reboot`, `no-automatic-reboot`, `reboot-metric`, `default` (idempotence included) and `absent-ssh-cidrs`.
    - `hardening/default` first failed at `verify`. Its `verify.yml` re-runs the role without the new required input, and the role refused, correctly. Supplying `hardening_automatic_reboot: false` there (arrangement only; no assertion changed) made it pass.
    - No container was left (`docker ps -a`).
- [x] 4.2 Run the `build` review over the committed diff of groups 1–3, then open PR 1 and let CI run. The operator merges it; both converges run on the merge.
  - PR #334, merged 2026-11-30 15:24 UTC as `fd186a8`. Host Converge run 46449935713 succeeded on `main-staging` and `main-production`, with `changed=9` on each: exactly this PR's nine new tasks.
- [x] 4.3 The operator confirms both converges. On each host, `cat /var/lib/host-metrics/reboot-required.prom` shows the metric, and `52unattended-upgrades-local` carries that environment's policy.
  - Confirmed by the operator 2026-11-30. Production: `52unattended-upgrades-local` holds `Automatic-Reboot "false"`, and the metric is `host_reboot_required 1`, first seen `1796053185`. Staging: the drop-in holds `Automatic-Reboot "true"`, `-Time "03:00"` and `-WithUsers "true"`, and the metric is `host_reboot_required 1`, first seen `1796053094`. Both hosts already had a reboot pending at the converge, so first-seen is the converge time, not the marker's.

## 5. Platform collection and alerts (PR 2)

- [x] 5.0 Merge the trunk into the branch, then dispatch the second test derivation for *A Pending Host Reboot Is Alerted On* against the committed plan (D5), and commit its tests before 5.1.
  - Trunk merged at `ac99d4a`. The second derivation was committed as `917e57b`: 40 tests in `.github/tests/test_a_pending_reboot_is_alerted_on.py`, 6 red at authoring.
- [x] 5.1 Add `--collector.textfile.directory=/host/root/var/lib/host-metrics` to node-exporter in `platform/docker-compose.yml`. Widen `TextfileMetricsUnreadable`'s summary and description to cover both directories. Verify with `.github/tests` asserting the flag and that no mount or network was added.
  - Done. Also recomputed `prometheus`'s `platform.config-checksum` (`6bc60c63ba83` → `f67aa418b8c2`), which `test_shipped_config_reaches_the_container` requires whenever the inline config moves.
- [x] 5.2 Add `HostRebootPending`, `HostRebootMetricAbsent` and `HostRebootMetricNotWrittenSinceBoot` per design D4, citing *A Pending Host Reboot Is Alerted On* in `openspec/specs/iac-platform-services/spec.md`. Verify with `.github/tests` asserting each rule's name, expression and `for:`, and that the runbook path is named. Run `promtool check rules` on the extracted rules if it is available locally; otherwise record it as not run.
  - Done. `HostRebootPending` names no host. By operator decision on 2026-11-30, the host is identified by its stack's own Slack channel; the spec scenario was amended first, and the assertion test-plan.md classified as *specified* for the old wording was then removed with it (design.md D4; test-plan.md, "Amended after derivation"). The stack label is the backlog entry `label-every-platform-alert-with-its-stack`.
  - `promtool` was not on this workstation, so it ran from the pinned `prom/prometheus:v3.16.0` image against the rules extracted from the compose file. `promtool check rules`: SUCCESS, 17 rules. `promtool test rules` passed for: `HostRebootPending` firing at 30 h plus 10 min and silent at about 28.4 h; `HostRebootMetricAbsent` silent at 29 min and firing at 31 min; `HostRebootMetricNotWrittenSinceBoot` silent at 14 min and firing at 16 min for a file older than the boot, while ignoring an application's metrics file, and silent for a file newer than the boot. The rule test file was a scratch file and is not committed.
- [x] 5.3 Verify (`openspec validate --all --strict`, `.github/tests`, `pre-commit run --all-files`), run the `build` review over PR 2's diff, and open PR 2. The operator merges it and confirms the platform deploy is healthy on both hosts.
  - PR #338 merged 2026-11-30T16:37:03Z as `3f63ec6`, which the operator confirmed. Platform Deploy run 46463957257 on that commit succeeded for `deploy (main-staging)` and `deploy (main-production)`. On 2026-12-01 at about 07:25 UTC, `docker ps` on both hosts showed `platform-node-exporter-1`, `platform-prometheus-1` and `platform-alertmanager-1` as `Up ... (healthy)`. `openspec validate --all --strict` was not used: it fails on 9 main specs already on the trunk, and CI runs `--all`, which passed 12/12.

## 6. Confirm the effect

- [x] 6.1 On both hosts, Prometheus shows `host_reboot_required` and none of the three new alerts firing (or `HostRebootPending` firing, if a reboot is genuinely pending and older than 30 hours).
  - Observed 2026-12-01 at about 07:25 UTC through each host's Prometheus API (`docker exec platform-prometheus-1 wget -qO- localhost:9090/api/v1/...`):
    - staging: `host_reboot_required` 1, first-seen 1796053094;
    - production: `host_reboot_required` 1, first-seen 1796053185;
    - on both hosts, `HostRebootPending`, `HostRebootMetricAbsent`, `HostRebootMetricNotWrittenSinceBoot` and `TextfileMetricsUnreadable` were `inactive`, health `ok`.
  - Both reboots have been pending for under 30 h. The marker dates from 2026-11-25, but first-seen is the converge time on 2026-11-30, as design D4 states.
- [x] 6.2 On `main-staging`, as root:
  - Stop the path unit, then write `/var/lib/host-metrics/reboot-required.prom` by hand (temp, `0644`, rename) with `host_reboot_required 1` and a first-seen time 31 hours ago. `HostRebootPending` reaches staging's own Slack channel, naming the runbook.
  - `systemctl start host-reboot-required-metric.service` (always-write mode); it resolves.
  - Then `touch -d` the file to a time before `node_boot_time_seconds`. `HostRebootMetricNotWrittenSinceBoot` fires after 15m. Start the service again; it resolves.
  - Drill, partial, 2026-12-01: the operator touched the file to before btime (path unit left running). `[FIRING] HostRebootMetricNotWrittenSinceBoot` reached staging's Slack channel at 10:25 local time, then `[RESOLVED]` at 10:35 after `systemctl start host-reboot-required-metric.service`. The `HostRebootPending` leg is to be observed from the real alert, about 21:40 UTC on 2026-12-01, instead of a hand-written file.
  - Drill, 2026-12-01: the operator deleted the file. `[FIRING] HostRebootMetricAbsent` reached staging's channel at 11:08 local time, and `[RESOLVED]` came at 11:18 after `systemctl start host-reboot-required-metric.service`. Afterwards the file read `host_reboot_required 1` with first-seen still 1796053094 (mode 644, root, written 09:16:50 UTC), so deleting the published file did not reset the age.
  - `HostRebootPending`, 2026-12-01: fired for real on both hosts at about 21:40 UTC. Each host's Prometheus shows it active from 21:39:46 UTC (production) and from 21:40 to 03:00 UTC (staging). Slack: the operator pasted `[FIRING] HostRebootPending` at 23:40 local time, naming `docs/runbook-reboot.md`, and a repeat at 03:45.
  - Then delete the file. `HostRebootMetricAbsent` fires after 30m. Start the service and the path unit; it resolves.
- [x] 6.3 Staging's automatic path: the next time a real update leaves `/run/reboot-required` on `main-staging`, observe that it rebooted at 03:00 UTC (`journalctl --list-boots`, `uptime`) and that the metric returned to `0`. Also record whether it rebooted on a marker that existed before a run with nothing to upgrade (design D4). If no such update arrives within the confirmation period, the operator decides whether to provoke one (`touch /run/reboot-required` before the day's upgrade run) or waive this observation.
  - Partial, 2026-12-01: staging's marker dates from 2026-11-25 06:08 UTC. Its first upgrade run after the policy converged (06:31 UTC) left a scheduled systemd shutdown: `/run/systemd/shutdown/scheduled` reads `MODE=reboot`, `USEC=1796180400000000`, i.e. 2026-12-02 03:00 UTC. Production has no scheduled shutdown. Not yet observed: the reboot itself.
  - Staging's `unattended-upgrades.log` (operator, as root) shows that run did upgrade a package: `2026-12-01 06:31:51 INFO Packages that will be upgraded: rsyslog`, then `06:32:01 WARNING Found /var/run/reboot-required, rebooting`. So it reboots on a marker that existed before the run, at least when the run upgrades something. Whether it does so when there is nothing to upgrade is still not observed.
  - Observed 2026-12-02: staging rebooted itself at 03:00 UTC. At 06:22 UTC, `uptime` read `up 3:22`; `/run/reboot-required` was absent; the metric file read `host_reboot_required 0`, written 03:00:27 UTC, after the boot. Staging's Prometheus `ALERTS{alertname="HostRebootPending"}` was `firing` from 21:40 UTC on 2026-12-01 until 03:00, and nothing was firing afterwards except `Watchdog`. The nothing-to-upgrade case was not observed: the run that booked this reboot upgraded `rsyslog`. Design D4's reason this needs no gate: `HostRebootPending` catches a window that does not clear.

## Workflow follow-up

- Archive: bring the branch back to the freshly fetched trunk and delete `docs/backlog/notice-a-pending-reboot-and-decide-what-does-it.md`. Update `alert-on-a-scheduled-units-own-output` (the directory and its contract exist), `close-public-ssh-and-manage-sshd-explicitly` (the reboot-half pointer) and `hold-every-platform-deploy-for-the-length-of-a-window` (no automatic production reboot to design with). Then commit the record and open its own pull request.

## Not performed

- Rebooting `main-production` by hand under `docs/runbook-reboot.md`, and seeing its `HostRebootPending` clear. This was not a task above, but the runbook's procedure was never run end to end by this change.
  Reason: on 2026-12-02 the operator declined to reboot production now. They judged the staging observations sufficient for this change: all three alerts fired and cleared on staging, `HostRebootPending` fired in production's own channel, and staging's automatic reboot cleared the metric. Production still has a reboot pending, first seen 1796053185 (2026-11-30). Its `HostRebootPending` stays active until the operator reboots it. The runbook's step 4 check was run read-only against both hosts on 2026-12-02 and read each one correctly.
