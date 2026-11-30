---
kind: change
waits_on: []
design_with: []
recorded_by: notice-a-pending-reboot-and-decide-what-does-it
re_checked: 2026-11-30
---

No platform alert can name the host it is about. Each stack's Prometheus scrapes only its own node-exporter, so `instance` reads `node-exporter:9100` on every host. `node_uname_info`'s `nodename` is the node-exporter container's ID. No compose variable in `platform/docker-compose.yml` carries the stack's name. Today an alert's host is known only from which stack's Slack webhook delivered it. That holds while each stack has its own channel, but it fails as soon as two stacks share one, and a forwarded or pasted alert loses it entirely.

The likely shape: `platform-deploy.yml` passes the stack's name into the compose file, and Prometheus sets it under `global.external_labels`. Every rule's annotations can then template `$externalLabels.stack`, and the Slack title can carry it too. The design must say which name is used (the stack's, such as `main-production`, rather than the OS hostname, which carries the company; see `docs/naming-conventions.md`). It must also say how the value is checked, given that the per-stack Environment values are otherwise invisible to `.github/tests`.

- **Kind**: It adds a deploy input and a Prometheus configuration value, touches `platform-deploy.yml` and every alert's text, and owes a delta to `iac-platform-services` (*Alerts Are Routed to Slack* or a new requirement). It also needs the operator's decision on which name.
- **Recorded by**: `notice-a-pending-reboot-and-decide-what-does-it`. That change's `HostRebootPending` was specified to name the host. The operator decided on 2026-11-30 to identify it by its stack's channel, as every other host alert is, rather than grow that change into the deploy workflow.
