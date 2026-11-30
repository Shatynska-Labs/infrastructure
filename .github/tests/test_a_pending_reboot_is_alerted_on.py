"""Static-assertion tests for alerting on a pending host reboot.

Derived from the delta specifications of the OpenSpec change
`notice-a-pending-reboot-and-decide-what-does-it` -- its second derivation
(that change's design.md, decision D5), covering only the requirement its
`iac-platform-services` delta adds -- before any implementation of that half
existed. The path the delta sits at is not written here: a change's artifacts
move when it is archived, and this repository's citation convention is to name
the change and the artifact in prose instead. That change's `test-plan.md`,
under "Derivation 2", carries the scenario-to-test map, the baseline, the
per-assertion classification, the unresolved project questions and the
scenarios covered only in part.

Requirement traced: *A Pending Host Reboot Is Alerted On* --
`openspec/specs/iac-platform-services/spec.md` (a requirement this change
adds, so its name resolves there once the change is archived).

Why this suite
--------------
Every property here is a static read of `platform/docker-compose.yml` (and the
presence of the runbook an alert names). Standard library plus PyYAML -- no
network, no credential, no container runtime, no Terraform binary, and nothing
here spawns a process.

WHAT NO ASSERTION HERE ESTABLISHES
----------------------------------
That an alert fires, or stays silent. Nothing here evaluates PromQL; the
expressions are read as text and checked for the shape the requirement and
design.md D4 give them. `promtool check rules` / `promtool test rules` would
evaluate them, and needs a binary this suite does not install; tasks.md 6.2
provokes each rule on staging.

Provenance
----------
Every assertion is annotated SPECIFIED (traces to SHALL text or a scenario in
the delta) or DERIVED (traces to design.md/tasks.md, or to this pass's own
judgement). Every check is a function over a path so that the fixture-driven
discriminators in `TestThePendingRebootChecksDiscriminate` can point it at
material the test supplies; those discriminators are what make this module's
green mean anything.

No helper is imported from a sibling test module: AGENTS.md ("Testing") records
that this suite has no shared arrangement, and that a derivation does not
import from `test_ci_configuration.py`. Everything this file needs is declared
below and listed in that change's `test-plan.md` under "Missing shared
arrangement".

Runner
------
    python3 -m unittest discover --start-directory .github/tests \\
        -p test_a_pending_reboot_is_alerted_on.py

    # a single test:
    python3 -m unittest discover --start-directory .github/tests \\
        -p test_a_pending_reboot_is_alerted_on.py \\
        -k TestAPendingHostRebootIsAlertedOn.test_node_exporter_collects_the_host_units_directory

Run from the repository root.

NOTHING IN THIS FILE EDITS, DELETES OR DISABLES AN EXISTING TEST.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Locally declared arrangement (no shared arrangement exists in this suite)
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

PLATFORM_COMPOSE = "platform/docker-compose.yml"
NODE_EXPORTER_IMAGE = "prom/node-exporter"
APPLICATION_NETWORK = "platform_edge"
RULES_CONFIG = "prometheus_rules"
TEXTFILE_FLAG = "--collector.textfile.directory="

# DERIVED -- design.md D2: the host-units directory, read through the root mount.
HOST_UNITS_DIR = "/var/lib/host-metrics"
APPLICATIONS_METRICS_GLOB = "/mnt/main/applications/*/metrics"

# DERIVED -- design.md D3/D4: series names, the runbook path, the rule names.
REBOOT_METRIC = "host_reboot_required"
FIRST_SEEN_METRIC = "host_reboot_required_first_seen_timestamp_seconds"
MTIME_METRIC = "node_textfile_mtime_seconds"
BOOT_METRIC = "node_boot_time_seconds"
RUNBOOK = "docs/runbook-reboot.md"

PENDING = "HostRebootPending"
ABSENT = "HostRebootMetricAbsent"
NOT_WRITTEN = "HostRebootMetricNotWrittenSinceBoot"
THREE_ALERTS = (PENDING, ABSENT, NOT_WRITTEN)
TEXTFILE_UNREADABLE = "TextfileMetricsUnreadable"

# SPECIFIED -- "pending for longer than 30 hours".
PENDING_THRESHOLD_SECONDS = 30 * 3600

# DERIVED -- design.md D4: `for:` of the two writer-health rules.
ABSENT_FOR_SECONDS = 30 * 60
NOT_WRITTEN_FOR_SECONDS = 15 * 60

# DERIVED -- design.md D4, verified there against node-exporter v1.13.1: the
# `file` label node-exporter gives the writer's file through the root mount.
REBOOT_FILE_LABEL = "/host/root/var/lib/host-metrics/reboot-required.prom"
# DERIVED -- files the not-written-since-boot matcher must not select: an
# application's file (whose age says nothing about this writer) and a sibling
# a later host unit writes into the same directory.
FOREIGN_FILE_LABELS = (
    "/host/root/mnt/main/applications/basis-api/metrics/backup.prom",
    "/host/root/var/lib/host-metrics/image-prune.prom",
)

_DURATION_PART = re.compile(r"(\d+)(ms|[smhdwy])")
_DURATION_UNITS = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800, "y": 31536000}


def read_required(path: Path) -> str:
    """A file's text, failing the calling test where it is absent."""
    if not path.is_file():
        raise AssertionError(f"{path} does not exist")
    return path.read_text(encoding="utf-8")


def compose_document(path: Path) -> dict:
    document = yaml.safe_load(read_required(path))
    if not isinstance(document, dict) or not isinstance(document.get("services"), dict):
        raise AssertionError(f"{path} declares no `services:` mapping")
    return document


def node_exporter_service(document: dict) -> dict:
    found = [
        definition
        for definition in document["services"].values()
        if isinstance(definition, dict)
        and str(definition.get("image", "")).split("@")[0].split(":")[0] == NODE_EXPORTER_IMAGE
    ]
    if len(found) != 1:
        raise AssertionError(
            f"expected exactly one service running {NODE_EXPORTER_IMAGE}, found {len(found)}"
        )
    return found[0]


def service_command(service: dict) -> list[str]:
    command = service.get("command")
    if command is None:
        return []
    if isinstance(command, str):
        return command.split()
    return [str(part) for part in command]


def service_mounts(service: dict) -> list[dict]:
    """Every volume entry as {source, target, read_only}, both Compose forms."""
    mounts = []
    for entry in service.get("volumes") or []:
        if isinstance(entry, str):
            parts = entry.split(":")
            if len(parts) == 1:
                mounts.append({"source": None, "target": parts[0], "read_only": False})
                continue
            options = parts[2].split(",") if len(parts) > 2 else []
            mounts.append({"source": parts[0], "target": parts[1], "read_only": "ro" in options})
        elif isinstance(entry, dict):
            mounts.append(
                {
                    "source": entry.get("source"),
                    "target": entry.get("target"),
                    "read_only": bool(entry.get("read_only")),
                }
            )
    return mounts


def service_networks(service: dict) -> list[str]:
    networks = service.get("networks")
    if isinstance(networks, (dict, list)):
        return [str(name) for name in networks]
    return []


def alerting_rules(path: Path) -> dict[str, dict]:
    """Every `alert:` rule in the inline `prometheus_rules` config, as Prometheus
    loads it: Compose's `$$` escaping is undone before parsing. An absent or
    empty config fails rather than yielding nothing."""
    configs = compose_document(path).get("configs")
    definition = configs.get(RULES_CONFIG) if isinstance(configs, dict) else None
    content = definition.get("content") if isinstance(definition, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise AssertionError(f"the `{RULES_CONFIG}` config carries no inline content")
    rules_document = yaml.safe_load(content.replace("$$", "$")) or {}
    rules: dict[str, dict] = {}
    for group in rules_document.get("groups") or []:
        for rule in (group or {}).get("rules") or []:
            if isinstance(rule, dict) and rule.get("alert"):
                rules[str(rule["alert"])] = rule
    if not rules:
        raise AssertionError(f"the `{RULES_CONFIG}` content declares no alerting rule")
    return rules


def _expr(rule: dict) -> str:
    return " ".join(str(rule.get("expr", "")).split())


def _word(name: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9_:]){re.escape(name)}(?![A-Za-z0-9_:])")


def _annotations(rule: dict) -> str:
    annotations = rule.get("annotations")
    if not isinstance(annotations, dict):
        return ""
    return "\n".join(str(value) for value in annotations.values())


def duration_seconds(value: object) -> float | None:
    """A Prometheus duration (`30m`, `1h30m`) in seconds; None where unparsable."""
    text = str(value or "").strip()
    if not text or _DURATION_PART.sub("", text):
        return None
    return sum(int(n) * _DURATION_UNITS[u] for n, u in _DURATION_PART.findall(text))


def _product(text: str) -> float | None:
    """A threshold written as a number or a product of numbers (`30 * 3600`)."""
    cleaned = text.replace("(", "").replace(")", "").replace(" ", "")
    if not cleaned or not re.fullmatch(r"[0-9.]+(\*[0-9.]+)*", cleaned):
        return None
    result = 1.0
    for factor in cleaned.split("*"):
        result *= float(factor)
    return result


def _promql_string(literal: str) -> str:
    return literal.replace('\\"', '"').replace("\\\\", "\\")


def file_matchers(expr: str) -> list[tuple[str, str]]:
    """Every `file` label matcher on the mtime series, as (operator, value)."""
    found = []
    for selector in re.finditer(rf"{re.escape(MTIME_METRIC)}\s*\{{([^}}]*)\}}", expr):
        for op, value in re.findall(r'\bfile\s*(=~|!~|!=|=)\s*"((?:[^"\\]|\\.)*)"', selector.group(1)):
            found.append((op, _promql_string(value)))
    return found


def matcher_selects(matchers: list[tuple[str, str]], label: str) -> bool:
    """Whether every matcher selects a series with this `file` label. PromQL
    regex matchers are fully anchored."""
    for op, value in matchers:
        try:
            if op == "=" and label != value:
                return False
            if op == "!=" and label == value:
                return False
            if op == "=~" and not re.fullmatch(value, label):
                return False
            if op == "!~" and re.fullmatch(value, label):
                return False
        except re.error:
            return False
    return True


# --------------------------------------------------------------------------
# Checks over a compose path
# --------------------------------------------------------------------------


def collection_offences(path: Path) -> list[str]:
    """Every way node-exporter fails to read the host-units directory through
    its read-only root mount, alongside the application directories, with no
    mount of its own for it and off the application network."""
    service = node_exporter_service(compose_document(path))
    offences = []
    mounts = service_mounts(service)
    root_mounts = [m for m in mounts if m["source"] == "/"]
    if not root_mounts:
        return ["node-exporter has no mount of the host's root filesystem"]
    if not all(m["read_only"] for m in root_mounts):
        offences.append("node-exporter's root filesystem mount is not read-only")
    targets = [str(m["target"]).rstrip("/") for m in root_mounts]
    flags = [part[len(TEXTFILE_FLAG):] for part in service_command(service) if part.startswith(TEXTFILE_FLAG)]
    wanted_host = [f"{t}{HOST_UNITS_DIR}" for t in targets]
    if not any(flag.rstrip("/") in wanted_host for flag in flags):
        offences.append(f"node-exporter's textfile directories are {flags}; none is {wanted_host}")
    wanted_apps = [f"{t}{APPLICATIONS_METRICS_GLOB}" for t in targets]
    if not any(flag in wanted_apps for flag in flags):
        offences.append(f"node-exporter no longer reads the application directories {wanted_apps}")
    for mount in mounts:
        source = str(mount["source"] or "").rstrip("/")
        if not source:
            continue
        if HOST_UNITS_DIR == source or HOST_UNITS_DIR.startswith(source + "/") or source.startswith(HOST_UNITS_DIR + "/"):
            offences.append(f"node-exporter mounts {source}, reaching the host-units directory other than through /")
    if APPLICATION_NETWORK in service_networks(service):
        offences.append(f"node-exporter is attached to {APPLICATION_NETWORK}")
    return offences


def pending_rule_offences(path: Path) -> list[str]:
    rules = alerting_rules(path)
    if PENDING not in rules:
        return [f"no rule named {PENDING}"]
    rule = rules[PENDING]
    expr = _expr(rule)
    offences = []
    if not re.search(rf"(?<![A-Za-z0-9_:]){REBOOT_METRIC}\s*==\s*1(?![0-9.])", expr):
        offences.append(f"{PENDING} does not require {REBOOT_METRIC} == 1: {expr!r}")
    if not re.search(r"\band\b", expr) or re.search(r"\b(or|unless)\b", expr):
        offences.append(f"{PENDING} does not conjoin pending with its age: {expr!r}")
    age = re.search(
        rf"\(?\s*time\(\)\s*-\s*{re.escape(FIRST_SEEN_METRIC)}\s*\)?\s*(>=?)\s*([0-9.\s*()]+)", expr
    )
    if not age:
        offences.append(f"{PENDING} does not compare the first observation's age with a threshold: {expr!r}")
    else:
        threshold = _product(age.group(2))
        if threshold != PENDING_THRESHOLD_SECONDS:
            offences.append(f"{PENDING}'s threshold is {age.group(2).strip()!r}, not 30 hours")
    annotations = _annotations(rule)
    # No host-label check: the operator decided 2026-11-30 that, like every
    # existing host alert, this one is identified by its stack's own alert
    # channel, since no label carries the host's name (test-plan.md,
    # Derivation 2, "Amended after derivation").
    if RUNBOOK not in annotations:
        offences.append(f"{PENDING}'s annotations do not point to {RUNBOOK}")
    return offences


def absent_rule_offences(path: Path) -> list[str]:
    rules = alerting_rules(path)
    if ABSENT not in rules:
        return [f"no rule named {ABSENT}"]
    rule = rules[ABSENT]
    expr = _expr(rule)
    offences = []
    if not re.fullmatch(rf"absent\(\s*{REBOOT_METRIC}\s*\)", expr):
        offences.append(f"{ABSENT} is not absent({REBOOT_METRIC}): {expr!r}")
    if duration_seconds(rule.get("for")) != ABSENT_FOR_SECONDS:
        offences.append(f"{ABSENT} waits {rule.get('for')!r}, not 30m")
    if not _annotations(rule).strip():
        offences.append(f"{ABSENT} carries no annotation stating what it means")
    return offences


def not_written_rule_offences(path: Path) -> list[str]:
    rules = alerting_rules(path)
    if NOT_WRITTEN not in rules:
        return [f"no rule named {NOT_WRITTEN}"]
    rule = rules[NOT_WRITTEN]
    expr = _expr(rule)
    offences = []
    matchers = file_matchers(expr)
    if not matchers:
        offences.append(f"{NOT_WRITTEN} does not select {MTIME_METRIC} by its file label: {expr!r}")
    else:
        if not matcher_selects(matchers, REBOOT_FILE_LABEL):
            offences.append(f"{NOT_WRITTEN}'s file matcher does not select {REBOOT_FILE_LABEL}")
        for foreign in FOREIGN_FILE_LABELS:
            if matcher_selects(matchers, foreign):
                offences.append(f"{NOT_WRITTEN}'s file matcher also selects {foreign}")
    if not re.search(rf"\}}\s*<\s*(on\s*\(\s*\)|ignoring\s*\(\s*file\s*\))\s*{BOOT_METRIC}\b", expr):
        offences.append(
            f"{NOT_WRITTEN} does not compare the file's mtime below {BOOT_METRIC} "
            f"across differing labels (on() or ignoring(file)): {expr!r}"
        )
    if duration_seconds(rule.get("for")) != NOT_WRITTEN_FOR_SECONDS:
        offences.append(f"{NOT_WRITTEN} waits {rule.get('for')!r}, not 15m")
    if not _annotations(rule).strip():
        offences.append(f"{NOT_WRITTEN} carries no annotation stating what it means")
    return offences


def severity_offences(path: Path) -> list[str]:
    rules = alerting_rules(path)
    offences = []
    for name in THREE_ALERTS:
        if name not in rules:
            offences.append(f"no rule named {name}")
            continue
        labels = rules[name].get("labels")
        severity = labels.get("severity") if isinstance(labels, dict) else None
        if severity != "warning":
            offences.append(f"{name}'s severity is {severity!r}, not 'warning'")
    return offences


def unreadable_rule_offences(path: Path) -> list[str]:
    rules = alerting_rules(path)
    if TEXTFILE_UNREADABLE not in rules:
        return [f"no rule named {TEXTFILE_UNREADABLE}"]
    annotations = _annotations(rules[TEXTFILE_UNREADABLE])
    offences = []
    if HOST_UNITS_DIR.lstrip("/") not in annotations:
        offences.append(f"{TEXTFILE_UNREADABLE}'s annotations do not name {HOST_UNITS_DIR}")
    if "mnt/main/applications" not in annotations:
        offences.append(f"{TEXTFILE_UNREADABLE}'s annotations no longer name the application directories")
    return offences


def runbook_offences(root: Path) -> list[str]:
    return [] if (root / RUNBOOK).is_file() else [f"{RUNBOOK} does not exist"]


# --------------------------------------------------------------------------
# Assertions over the committed stack
# --------------------------------------------------------------------------


class TestAPendingHostRebootIsAlertedOn(unittest.TestCase):
    """*A Pending Host Reboot Is Alerted On*. RED until tasks.md 5.1 and 5.2
    land, except `test_the_procedure_the_alert_names_exists`, whose target
    PR 1 already committed."""

    def test_node_exporter_collects_the_host_units_directory(self) -> None:
        """SPECIFIED -- "collect the host-units metrics directory through
        node-exporter's textfile collector and existing read-only root
        filesystem mount, alongside the application metrics directories";
        scenario "Collection attaches no monitoring service to the application
        network" ("no new mount and no new network" -- partly: see
        test-plan.md). DERIVED: the directory `/var/lib/host-metrics` and the
        flag's spelling (design.md D2)."""
        self.assertEqual([], collection_offences(ROOT / PLATFORM_COMPOSE))

    def test_a_reboot_pending_beyond_thirty_hours_is_alerted_on(self) -> None:
        """SPECIFIED -- scenarios "A reboot pending too long raises an alert"
        (pointing to the procedure) and "A reboot pending
        briefly raises nothing" (a 30-hour threshold on the first observation's
        age, conjoined with pending). DERIVED: the rule name, series names, the
        expression's form and `docs/runbook-reboot.md` (design.md D3, D4, D6)."""
        self.assertEqual([], pending_rule_offences(ROOT / PLATFORM_COMPOSE))

    def test_a_missing_metric_is_alerted_on(self) -> None:
        """SPECIFIED -- scenario "A missing pending-reboot metric raises an
        alert" ("for a sustained period"). DERIVED: the name, `absent(...)`,
        `for: 30m` (design.md D4)."""
        self.assertEqual([], absent_rule_offences(ROOT / PLATFORM_COMPOSE))

    def test_a_metric_not_written_since_boot_is_alerted_on(self) -> None:
        """SPECIFIED -- scenario "A metric not written since the last boot
        raises an alert" ("last modified before the host's last boot, for a
        sustained period"). DERIVED: the name, the series, the `file` label
        form, the vector matching and `for: 15m` (design.md D4)."""
        self.assertEqual([], not_written_rule_offences(ROOT / PLATFORM_COMPOSE))

    def test_the_three_rules_are_warnings(self) -> None:
        """DERIVED -- design.md D4: all three at severity `warning`."""
        self.assertEqual([], severity_offences(ROOT / PLATFORM_COMPOSE))

    def test_the_unreadable_rule_describes_both_directories(self) -> None:
        """DERIVED -- design.md D2 and tasks.md 5.1: `TextfileMetricsUnreadable`'s
        annotations widened to the host-units directory, still naming the
        application ones."""
        self.assertEqual([], unreadable_rule_offences(ROOT / PLATFORM_COMPOSE))

    def test_the_procedure_the_alert_names_exists(self) -> None:
        """DERIVED -- the path the pending alert points to is a committed file
        (design.md D6)."""
        self.assertEqual([], runbook_offences(ROOT))


# --------------------------------------------------------------------------
# Fixture-driven discriminators
# --------------------------------------------------------------------------


class TestThePendingRebootChecksDiscriminate(unittest.TestCase):
    """Every check above, run over material built to pass and then to fail."""

    GOOD_RULES = {
        "groups": [
            {
                "name": "host",
                "rules": [
                    {
                        "alert": TEXTFILE_UNREADABLE,
                        "expr": "node_textfile_scrape_error == 1",
                        "for": "15m",
                        "annotations": {
                            "summary": "A textfile metrics file is unreadable",
                            "description": "Under /mnt/main/applications/*/metrics or /var/lib/host-metrics.",
                        },
                    },
                    {
                        "alert": PENDING,
                        "expr": f"{REBOOT_METRIC} == 1 and (time() - {FIRST_SEEN_METRIC}) > 30 * 3600",
                        "labels": {"severity": "warning"},
                        "annotations": {
                            "summary": "Reboot pending on {{ $$externalLabels.host }}",
                            "description": f"See {RUNBOOK}.",
                        },
                    },
                    {
                        "alert": ABSENT,
                        "expr": f"absent({REBOOT_METRIC})",
                        "for": "30m",
                        "labels": {"severity": "warning"},
                        "annotations": {"summary": "Pending reboots are not being observed"},
                    },
                    {
                        "alert": NOT_WRITTEN,
                        "expr": f'{MTIME_METRIC}{{file=~".*/reboot-required.prom"}} < on() {BOOT_METRIC}',
                        "for": "15m",
                        "labels": {"severity": "warning"},
                        "annotations": {"summary": "The reboot writer did not run at boot"},
                    },
                ],
            }
        ]
    }

    GOOD_COMMAND = (
        "--path.rootfs=/host/root",
        "--collector.textfile.directory=/host/root/mnt/main/applications/*/metrics",
        "--collector.textfile.directory=/host/root/var/lib/host-metrics",
    )

    def _compose(
        self,
        *,
        command: object = GOOD_COMMAND,
        volumes: object = ("/:/host/root:ro", "/proc:/host/proc:ro"),
        networks: object = ("platform_monitoring",),
        rules: dict | None = None,
    ) -> Path:
        document = {
            "services": {
                "node-exporter": {
                    "image": "prom/node-exporter:v1.13.1",
                    "command": list(command) if not isinstance(command, str) else command,
                    "volumes": list(volumes),
                    "networks": list(networks),
                }
            },
            "configs": {
                RULES_CONFIG: {"content": yaml.safe_dump(rules if rules is not None else self.GOOD_RULES)},
            },
        }
        directory = Path(tempfile.mkdtemp(prefix="pending-reboot-compose-"))
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        path = directory / "docker-compose.yml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        return path

    def _rules_with(self, name: str, **changes: object) -> dict:
        rules = yaml.safe_load(yaml.safe_dump(self.GOOD_RULES))
        for rule in rules["groups"][0]["rules"]:
            if rule["alert"] == name:
                rule.update(changes)
                for key, value in list(rule.items()):
                    if value is None:
                        del rule[key]
        return rules

    def _rules_without(self, name: str) -> dict:
        rules = yaml.safe_load(yaml.safe_dump(self.GOOD_RULES))
        rules["groups"][0]["rules"] = [r for r in rules["groups"][0]["rules"] if r["alert"] != name]
        return rules

    # -- accepted -------------------------------------------------------------

    def test_a_stack_satisfying_every_property_is_accepted(self) -> None:
        path = self._compose()
        self.assertEqual([], collection_offences(path))
        self.assertEqual([], pending_rule_offences(path))
        self.assertEqual([], absent_rule_offences(path))
        self.assertEqual([], not_written_rule_offences(path))
        self.assertEqual([], severity_offences(path))
        self.assertEqual([], unreadable_rule_offences(path))

    def test_equivalent_spellings_are_accepted(self) -> None:
        rules = self._rules_with(
            PENDING, expr=f"{REBOOT_METRIC} == 1 and time() - {FIRST_SEEN_METRIC} > 108000"
        )
        rules = yaml.safe_load(yaml.safe_dump(rules))
        for rule in rules["groups"][0]["rules"]:
            if rule["alert"] == NOT_WRITTEN:
                rule["expr"] = f'{MTIME_METRIC}{{file="{REBOOT_FILE_LABEL}"}} < ignoring(file) {BOOT_METRIC}'
                rule["for"] = "900s"
        path = self._compose(rules=rules)
        self.assertEqual([], pending_rule_offences(path))
        self.assertEqual([], not_written_rule_offences(path))

    def test_a_string_command_is_read(self) -> None:
        self.assertEqual([], collection_offences(self._compose(command=" ".join(self.GOOD_COMMAND))))

    # -- collection -----------------------------------------------------------

    def test_no_host_units_flag_is_reported(self) -> None:
        path = self._compose(command=self.GOOD_COMMAND[:2])
        self.assertTrue(any(HOST_UNITS_DIR in o for o in collection_offences(path)))

    def test_a_host_units_flag_outside_the_root_mount_is_reported(self) -> None:
        path = self._compose(command=[*self.GOOD_COMMAND[:2], f"{TEXTFILE_FLAG}{HOST_UNITS_DIR}"])
        self.assertNotEqual([], collection_offences(path))

    def test_replacing_the_application_flag_is_reported(self) -> None:
        path = self._compose(command=[self.GOOD_COMMAND[0], self.GOOD_COMMAND[2]])
        self.assertTrue(any("application" in o for o in collection_offences(path)))

    def test_a_direct_mount_of_the_host_units_directory_is_reported(self) -> None:
        path = self._compose(
            command=[*self.GOOD_COMMAND[:2], f"{TEXTFILE_FLAG}/host-metrics"],
            volumes=["/:/host/root:ro", "/var/lib/host-metrics:/host-metrics:ro"],
        )
        offences = collection_offences(path)
        self.assertTrue(any("mounts /var/lib/host-metrics" in o for o in offences), offences)

    def test_a_writable_root_mount_is_reported(self) -> None:
        self.assertNotEqual([], collection_offences(self._compose(volumes=["/:/host/root"])))

    def test_the_application_network_is_reported(self) -> None:
        path = self._compose(networks=["platform_monitoring", APPLICATION_NETWORK])
        self.assertTrue(any(APPLICATION_NETWORK in o for o in collection_offences(path)))

    # -- HostRebootPending ----------------------------------------------------

    def test_a_missing_pending_rule_is_reported(self) -> None:
        path = self._compose(rules=self._rules_without(PENDING))
        self.assertEqual([f"no rule named {PENDING}"], pending_rule_offences(path))

    def test_a_shorter_threshold_is_reported(self) -> None:
        rules = self._rules_with(PENDING, expr=f"{REBOOT_METRIC} == 1 and (time() - {FIRST_SEEN_METRIC}) > 24 * 3600")
        self.assertNotEqual([], pending_rule_offences(self._compose(rules=rules)))

    def test_an_age_not_taken_from_the_first_observation_is_reported(self) -> None:
        rules = self._rules_with(PENDING, expr=f"{REBOOT_METRIC} == 1", **{"for": "30h"})
        self.assertNotEqual([], pending_rule_offences(self._compose(rules=rules)))

    def test_a_rule_not_requiring_pending_is_reported(self) -> None:
        rules = self._rules_with(PENDING, expr=f"{REBOOT_METRIC} == 0 and (time() - {FIRST_SEEN_METRIC}) > 30 * 3600")
        self.assertNotEqual([], pending_rule_offences(self._compose(rules=rules)))

    def test_a_disjunction_is_reported(self) -> None:
        rules = self._rules_with(PENDING, expr=f"{REBOOT_METRIC} == 1 or (time() - {FIRST_SEEN_METRIC}) > 30 * 3600")
        self.assertNotEqual([], pending_rule_offences(self._compose(rules=rules)))

    def test_annotations_naming_no_runbook_are_reported(self) -> None:
        rules = self._rules_with(PENDING, annotations={"summary": "Reboot pending on {{ $labels.instance }}"})
        offences = pending_rule_offences(self._compose(rules=rules))
        self.assertTrue(any(RUNBOOK in o for o in offences), offences)

    # -- HostRebootMetricAbsent -----------------------------------------------

    def test_a_missing_absent_rule_is_reported(self) -> None:
        path = self._compose(rules=self._rules_without(ABSENT))
        self.assertEqual([f"no rule named {ABSENT}"], absent_rule_offences(path))

    def test_an_absent_rule_over_another_series_is_reported(self) -> None:
        rules = self._rules_with(ABSENT, expr=f"absent({FIRST_SEEN_METRIC})")
        self.assertNotEqual([], absent_rule_offences(self._compose(rules=rules)))

    def test_an_absent_rule_firing_at_once_is_reported(self) -> None:
        rules = self._rules_with(ABSENT, **{"for": None})
        self.assertNotEqual([], absent_rule_offences(self._compose(rules=rules)))

    def test_an_absent_rule_with_no_annotation_is_reported(self) -> None:
        rules = self._rules_with(ABSENT, annotations=None)
        self.assertNotEqual([], absent_rule_offences(self._compose(rules=rules)))

    # -- HostRebootMetricNotWrittenSinceBoot ----------------------------------

    def test_a_missing_not_written_rule_is_reported(self) -> None:
        path = self._compose(rules=self._rules_without(NOT_WRITTEN))
        self.assertEqual([f"no rule named {NOT_WRITTEN}"], not_written_rule_offences(path))

    def test_a_matcher_not_selecting_the_writers_file_is_reported(self) -> None:
        rules = self._rules_with(
            NOT_WRITTEN, expr=f'{MTIME_METRIC}{{file="/var/lib/host-metrics/reboot-required.prom"}} < on() {BOOT_METRIC}'
        )
        self.assertNotEqual([], not_written_rule_offences(self._compose(rules=rules)))

    def test_a_matcher_selecting_every_file_is_reported(self) -> None:
        rules = self._rules_with(NOT_WRITTEN, expr=f'{MTIME_METRIC}{{file=~".*"}} < on() {BOOT_METRIC}')
        offences = not_written_rule_offences(self._compose(rules=rules))
        self.assertTrue(any("also selects" in o for o in offences), offences)

    def test_no_file_matcher_is_reported(self) -> None:
        rules = self._rules_with(NOT_WRITTEN, expr=f"{MTIME_METRIC} < on() {BOOT_METRIC}")
        self.assertNotEqual([], not_written_rule_offences(self._compose(rules=rules)))

    def test_a_comparison_that_cannot_match_across_labels_is_reported(self) -> None:
        rules = self._rules_with(
            NOT_WRITTEN, expr=f'{MTIME_METRIC}{{file=~".*/reboot-required.prom"}} < {BOOT_METRIC}'
        )
        self.assertNotEqual([], not_written_rule_offences(self._compose(rules=rules)))

    def test_the_comparison_reversed_is_reported(self) -> None:
        rules = self._rules_with(
            NOT_WRITTEN, expr=f'{MTIME_METRIC}{{file=~".*/reboot-required.prom"}} > on() {BOOT_METRIC}'
        )
        self.assertNotEqual([], not_written_rule_offences(self._compose(rules=rules)))

    def test_a_not_written_rule_firing_at_once_is_reported(self) -> None:
        rules = self._rules_with(NOT_WRITTEN, **{"for": "0m"})
        self.assertNotEqual([], not_written_rule_offences(self._compose(rules=rules)))

    # -- severity, the widened rule, the runbook ------------------------------

    def test_another_severity_is_reported(self) -> None:
        rules = self._rules_with(ABSENT, labels={"severity": "critical"})
        self.assertEqual([f"{ABSENT}'s severity is 'critical', not 'warning'"], severity_offences(self._compose(rules=rules)))

    def test_an_unwidened_unreadable_rule_is_reported(self) -> None:
        rules = self._rules_with(
            TEXTFILE_UNREADABLE,
            annotations={"summary": "Unreadable", "description": "Under /mnt/main/applications/*/metrics."},
        )
        offences = unreadable_rule_offences(self._compose(rules=rules))
        self.assertEqual([f"{TEXTFILE_UNREADABLE}'s annotations do not name {HOST_UNITS_DIR}"], offences)

    def test_an_unreadable_rule_losing_the_applications_is_reported(self) -> None:
        rules = self._rules_with(
            TEXTFILE_UNREADABLE, annotations={"summary": "Unreadable", "description": "Under /var/lib/host-metrics."}
        )
        self.assertNotEqual([], unreadable_rule_offences(self._compose(rules=rules)))

    def test_an_absent_runbook_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            self.assertNotEqual([], runbook_offences(Path(root)))
            (Path(root) / "docs").mkdir()
            (Path(root) / RUNBOOK).write_text("# Reboot\n", encoding="utf-8")
            self.assertEqual([], runbook_offences(Path(root)))

    def test_a_stack_with_no_rules_fails_rather_than_passing(self) -> None:
        with self.assertRaises(AssertionError):
            pending_rule_offences(self._compose(rules={"groups": []}))

    def test_an_absent_compose_file_fails_rather_than_passing(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(AssertionError):
                collection_offences(Path(root) / PLATFORM_COMPOSE)



# ---------------------------------------------------------------------------
# Added after derivation (test-plan.md, Derivation 2, "Amended after
# derivation"): the amended scenario *A reboot pending too long raises an
# alert* says the alert fires "through that host's own stack's alert channel".
# Which channel a stack's webhook reaches is a per-Environment secret no static
# read can see; what a static read CAN see is that no child route diverts the
# three rules from the root receiver, which is the stack's Slack.
# ---------------------------------------------------------------------------
ALERTMANAGER_CONFIG = "alertmanager_config"


def _alertmanager_document(path: Path) -> dict:
    configs = compose_document(path).get("configs")
    definition = configs.get(ALERTMANAGER_CONFIG) if isinstance(configs, dict) else None
    content = definition.get("content") if isinstance(definition, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise AssertionError(f"the `{ALERTMANAGER_CONFIG}` config carries no inline content")
    return yaml.safe_load(content) or {}


def _route_names_alert(route: dict, name: str) -> bool:
    rendered = yaml.safe_dump({key: route.get(key) for key in ("matchers", "match", "match_re") if key in route})
    return name in rendered


def routing_offences(path: Path) -> list[str]:
    """Every one of the three alerts a child route sends somewhere other than
    the root receiver every other rule reaches."""
    document = _alertmanager_document(path)
    route = document.get("route") or {}
    root_receiver = route.get("receiver")
    receivers = [r.get("name") for r in document.get("receivers") or [] if isinstance(r, dict)]
    if not root_receiver or root_receiver not in receivers:
        return [f"the root route's receiver {root_receiver!r} is not declared"]
    offences = []
    stack = list(route.get("routes") or [])
    while stack:
        child = stack.pop()
        if not isinstance(child, dict):
            continue
        stack.extend(child.get("routes") or [])
        for name in THREE_ALERTS:
            receiver = child.get("receiver")
            if _route_names_alert(child, name) and receiver not in (None, root_receiver):
                offences.append(f"{name} is routed to {receiver}")
    return offences


class TestThePendingRebootAlertsReachTheStacksChannel(unittest.TestCase):
    """*A Pending Host Reboot Is Alerted On*, scenario *A reboot pending too
    long raises an alert*, as amended."""

    def test_no_route_diverts_the_three_alerts_from_the_root_receiver(self) -> None:
        """SPECIFIED -- "SHALL fire through that host's own stack's alert
        channel". The channel itself is the stack's secret; the static half is
        that the rules reach the root receiver."""
        self.assertEqual([], routing_offences(ROOT / PLATFORM_COMPOSE))


class TestTheRoutingCheckDiscriminates(unittest.TestCase):
    def _compose_with_route(self, child: dict) -> Path:
        document = compose_document(ROOT / PLATFORM_COMPOSE)
        alertmanager = _alertmanager_document(ROOT / PLATFORM_COMPOSE)
        route = alertmanager.setdefault("route", {})
        route["routes"] = list(route.get("routes") or []) + [child]
        document["configs"][ALERTMANAGER_CONFIG]["content"] = yaml.safe_dump(alertmanager)
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, directory)
        path = directory / "docker-compose.yml"
        path.write_text(yaml.safe_dump(document), encoding="utf-8")
        return path

    def test_a_diverting_route_is_reported(self) -> None:
        path = self._compose_with_route({"matchers": [f'alertname="{PENDING}"'], "receiver": "deadmansswitch"})
        self.assertEqual([f"{PENDING} is routed to deadmansswitch"], routing_offences(path))

    def test_a_route_to_the_root_receiver_is_not_reported(self) -> None:
        root = _alertmanager_document(ROOT / PLATFORM_COMPOSE)["route"]["receiver"]
        path = self._compose_with_route({"matchers": [f'alertname="{ABSENT}"'], "receiver": root})
        self.assertEqual([], routing_offences(path))


if __name__ == "__main__":
    unittest.main()
