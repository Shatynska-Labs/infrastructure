---
kind: change
waits_on: []
design_with: []
recorded_by: notice-a-pending-reboot-and-decide-what-does-it
re_checked: 2026-12-02
---

An alert that is firing when a host reboots never gets a `[RESOLVED]` message in Slack. Alertmanager runs in `platform/docker-compose.yml` on the same host and holds active alerts only in memory. After the reboot, Prometheus no longer evaluates the condition as true and keeps no record that the alert was firing, so neither side ever sends the resolution. Observed on `main-staging` on 2026-12-02: `HostRebootPending` fired at 21:40 UTC, the automatic reboot at 03:00 cleared it, and Slack's last message for it is the `[FIRING]` one. Alertmanager's logs show a clean restart at 03:00:32 and no notification after it. The channel is left showing a problem that no longer exists. This hits every alert the platform raises, and the reboot alerts most of all, since a reboot is exactly what clears them. Every automatic staging reboot and every production reboot under `docs/runbook-reboot.md` will repeat it.

Options to weigh: persist Alertmanager's active alerts or have Prometheus resend recently resolved alerts after a restart (check what `prom/alertmanager` and Prometheus support today); post a "host booted" message from the platform so the channel shows a reboot happened; or accept it and say so in the alert text.

- **Kind**: A change. It owes a delta to `iac-platform-services` (*Alerts Are Routed to Slack*, or a requirement on resolution), and the operator must choose between the options.
- **Recorded by**: `notice-a-pending-reboot-and-decide-what-does-it`. That change found it during its confirmation step. It is a property of the platform's alert delivery, not of the reboot alerts, and fixing it is larger than that change. The change corrected its own runbook so it no longer promises a `[RESOLVED]` message.
