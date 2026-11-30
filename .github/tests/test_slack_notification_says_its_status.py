"""Static assertion that a Slack notification says whether it fires or resolves.

Recorded as the backlog fix `say-resolved-in-a-resolved-slack-alert`. The
`slack` receiver in `platform/docker-compose.yml`'s `alertmanager_config` sets
`send_resolved: true`; with a title of the alertname alone, a resolve notice
read exactly like the alert it resolved, and only Slack's attachment colour
told them apart. The title therefore carries `.Status`, and keeps
`.CommonLabels.alertname`, which `name-every-alert-in-a-grouped-slack-notification`
relies on to name a grouped notification.

A static read of one committed file: standard library, `yaml`, and the helpers
of `test_ci_configuration.py`, with no subprocess or network call.

    python3 -m unittest discover --start-directory .github/tests
"""

from __future__ import annotations

import unittest

import yaml

from test_ci_configuration import config_content

ALERTMANAGER_CONFIG = "alertmanager_config"


def slack_configs() -> list[dict]:
    document = yaml.safe_load(config_content(ALERTMANAGER_CONFIG) or "") or {}
    found = [
        entry
        for receiver in document.get("receivers") or []
        if isinstance(receiver, dict)
        for entry in receiver.get("slack_configs") or []
        if isinstance(entry, dict)
    ]
    if not found:
        raise AssertionError(
            f"`{ALERTMANAGER_CONFIG}` declares no `slack_configs`, so this "
            f"assertion would pass having read nothing"
        )
    return found


class TestASlackNotificationSaysItsStatus(unittest.TestCase):
    def test_a_receiver_that_sends_resolved_titles_with_the_status(self) -> None:
        offenders = [
            entry.get("title")
            for entry in slack_configs()
            if entry.get("send_resolved") and ".Status" not in str(entry.get("title") or "")
        ]
        self.assertEqual(
            [],
            offenders,
            "a Slack receiver with send_resolved: true has a title that does not "
            "render .Status, so its resolve notice reads like the alert it resolves",
        )

    def test_the_title_still_names_the_alert(self) -> None:
        offenders = [
            entry.get("title")
            for entry in slack_configs()
            if ".CommonLabels.alertname" not in str(entry.get("title") or "")
        ]
        self.assertEqual(
            [],
            offenders,
            "a Slack title no longer renders .CommonLabels.alertname, the one label "
            "every route groups by and so the one that names a grouped notification",
        )


if __name__ == "__main__":
    unittest.main()
