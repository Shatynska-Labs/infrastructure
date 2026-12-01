---
kind: change
waits_on: []
design_with: [perform-the-stack-separation-check-that-was-never-run]
workstream: name-the-stack-and-subject-in-every-alert
recorded_by: notice-a-pending-reboot-and-decide-what-does-it
re_checked: 2026-12-01
---

No platform alert can name the host it is about. Each stack's Prometheus scrapes only its own node-exporter, so `instance` reads `node-exporter:9100` on every host. `node_uname_info`'s `nodename` is the node-exporter container's ID. No compose variable in `platform/docker-compose.yml` carries the stack's name, Prometheus there declares no `external_labels`, and Alertmanager routes group on labels that name no host or stack, so staging's and production's alerts are identical text. Today an alert's host is known only from which stack's Slack webhook delivered it (`PLATFORM_SLACK_WEBHOOK_URL` and `PLATFORM_DEADMANSWITCH_URL`, `docs/bootstrap-a-new-host.md` §7.3). Nothing enforces that: paste one stack's webhook into the other's Environment and alerts merge silently, two stacks sharing a channel lose it, a forwarded or pasted alert loses it entirely, and `.github/tests` cannot read repository settings.

The likely shape: `platform-deploy.yml` passes the stack's name into the compose file, and Prometheus sets it under `global.external_labels`, with a regenerated `platform.config-checksum`. Every rule's annotations can then template `$externalLabels.stack`, and the Slack title can carry it too. The design must settle which name is used: the stack's (`main-staging`) or the environment's (`staging`), which are different axes, and not the OS hostname, which carries the company (see `docs/naming-conventions.md`). It must also settle whether the value is derived from `PLATFORM_DEPLOY_HOST` rather than added as a secret, whether Alertmanager routes group on it, and how the value is checked, given that the per-stack Environment values are otherwise invisible to `.github/tests`.

- **Kind**: It adds a deploy input and a Prometheus configuration value, touches `platform-deploy.yml` and every alert's text, and owes deltas to `iac-platform-services` (*Alerts Are Routed to Slack* or a new requirement) and `iac-platform-deploy-pipeline` (the new rendered value). It also needs the operator's decision on which name.
- **Recorded by**: `notice-a-pending-reboot-and-decide-what-does-it`. That change's `HostRebootPending` was specified to name the host. The operator decided on 2026-11-30 to identify it by its stack's channel, as every other host alert is, rather than grow that change into the deploy workflow. `deploy-the-platform-stack-per-environment`, which put the stack on a second host and declared parameterising the Compose file a Non-Goal, had recorded the same gap as `label-each-stack-s-alerts-with-the-stack-they-came-from`; that entry was folded into this one on 2026-12-01.
