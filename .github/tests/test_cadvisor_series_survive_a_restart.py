"""A container's cAdvisor series survive its restarts.

Traces to openspec/specs/iac-platform-services/spec.md, "Metrics-Based
Alerting Covers Host and Service Health" (an OOM kill or a restart loop SHALL
raise an alert). cAdvisor labels every series with the container's restart
count, so each restart starts a new series and a container in an OOM or crash
loop leaves about one sample per series -- too few for increase() or changes()
in ContainerRestartingOrOOMKilled to fire. Measured on main-staging on
2026-11-30; this asserts Prometheus's cadvisor job drops that label.
"""

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLATFORM_COMPOSE = ROOT / "platform" / "docker-compose.yml"
RESTART_COUNT_LABEL = "container_label_restartcount"


def scrape_job(name: str) -> dict:
    document = yaml.safe_load(PLATFORM_COMPOSE.read_text())
    config = yaml.safe_load(document["configs"]["prometheus_config"]["content"])
    for job in config.get("scrape_configs") or []:
        if job.get("job_name") == name:
            return job
    raise AssertionError(f"prometheus_config has no `{name}` scrape job")


def dropped_labels(job: dict, candidates: list[str]) -> list[str]:
    """The candidate labels a job's metric_relabel_configs drop."""
    dropped = []
    for rule in job.get("metric_relabel_configs") or []:
        if rule.get("action") != "labeldrop":
            continue
        pattern = re.compile(rule.get("regex", "(.*)"))
        dropped.extend(label for label in candidates if pattern.fullmatch(label))
    return dropped


class TestCadvisorSeriesSurviveARestart(unittest.TestCase):
    def test_the_restart_count_label_is_dropped(self) -> None:
        self.assertIn(
            RESTART_COUNT_LABEL,
            dropped_labels(scrape_job("cadvisor"), [RESTART_COUNT_LABEL]),
            "the cadvisor job keeps container_label_restartcount, so every restart starts a new "
            "series and ContainerRestartingOrOOMKilled cannot fire on a restarting container",
        )


class TestTheseChecksDiscriminate(unittest.TestCase):
    def test_a_job_without_relabelling_drops_nothing(self) -> None:
        self.assertEqual([], dropped_labels({}, [RESTART_COUNT_LABEL]))

    def test_a_keep_rule_drops_nothing(self) -> None:
        job = {"metric_relabel_configs": [{"action": "labelkeep", "regex": RESTART_COUNT_LABEL}]}
        self.assertEqual([], dropped_labels(job, [RESTART_COUNT_LABEL]))

    def test_a_regex_is_matched_whole(self) -> None:
        job = {"metric_relabel_configs": [{"action": "labeldrop", "regex": "container_label_restart"}]}
        self.assertEqual([], dropped_labels(job, [RESTART_COUNT_LABEL]))


if __name__ == "__main__":
    unittest.main()
