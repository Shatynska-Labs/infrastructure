"""cAdvisor is given a source for OOM-kill events.

Traces to openspec/specs/iac-platform-services/spec.md, "Host and Container
Metrics Are Collected" (an OOM kill SHALL be visible as a metric) and
"Metrics-Based Alerting Covers Host and Service Health" (an OOM kill SHALL
raise an alert). cAdvisor reads OOM kills from the kernel log: without
/dev/kmsg it disables OOM events and container_oom_events_total stays 0 for
every container, and on hosts with kernel.dmesg_restrict=1 the device is
unreadable without CAP_SYSLOG. Both were measured on main-staging on
2026-11-30; this asserts the committed definition keeps both.
"""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLATFORM_COMPOSE = ROOT / "platform" / "docker-compose.yml"


def cadvisor_service() -> dict:
    document = yaml.safe_load(PLATFORM_COMPOSE.read_text())
    services = document.get("services") or {}
    if "cadvisor" not in services:
        raise AssertionError("platform/docker-compose.yml defines no `cadvisor` service")
    return services["cadvisor"]


def device_paths(service: dict) -> list[str]:
    """Host-side paths of a service's `devices`, in either Compose form."""
    paths = []
    for entry in service.get("devices") or []:
        if isinstance(entry, dict):
            paths.append(str(entry.get("source", "")))
        else:
            paths.append(str(entry).split(":", 1)[0])
    return paths


class TestCadvisorReadsOomEvents(unittest.TestCase):
    def test_the_kernel_log_is_passed_through(self) -> None:
        self.assertIn(
            "/dev/kmsg",
            device_paths(cadvisor_service()),
            "cadvisor has no /dev/kmsg, so it disables OOM events and no OOM kill is ever counted",
        )

    def test_it_may_read_the_kernel_log(self) -> None:
        caps = {str(cap).upper().removeprefix("CAP_") for cap in cadvisor_service().get("cap_add") or []}
        self.assertIn(
            "SYSLOG",
            caps,
            "without CAP_SYSLOG, /dev/kmsg is refused on a host with kernel.dmesg_restrict=1",
        )


class TestTheseChecksDiscriminate(unittest.TestCase):
    def test_device_paths_reads_both_compose_forms(self) -> None:
        self.assertEqual(
            ["/dev/kmsg", "/dev/kmsg", "/dev/null"],
            device_paths(
                {"devices": ["/dev/kmsg", "/dev/kmsg:/dev/kmsg", {"source": "/dev/null", "target": "/dev/null"}]}
            ),
        )

    def test_a_service_without_devices_has_none(self) -> None:
        self.assertEqual([], device_paths({}))


if __name__ == "__main__":
    unittest.main()
