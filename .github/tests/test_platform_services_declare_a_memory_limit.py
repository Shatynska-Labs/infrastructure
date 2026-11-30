"""Static-assertion tests for bounding every shared-stack service's memory, and
for the alert that reports a container approaching its memory limit.

Derived from the delta specification of the OpenSpec change
`size-platform-container-resource-limits`, before any implementation of that
change existed -- from that delta at commit `45002a9`, the commit holding the
approved plan. The path that delta sits at is not written here: a change's
artifacts move when it is archived, and this repository's citation convention is
to name the change and the artifact in prose instead.

The delta adds two requirements to `iac-platform-services` -- *Shared-Stack
Services Declare a Memory Limit* and *Shared-Stack Memory Limits Are Sized From
Observation* -- and modifies a third, *Metrics-Based Alerting Covers Host and
Service Health*, all held in `openspec/specs/iac-platform-services/spec.md` once
that change is archived. Each class below names the requirement and scenario it
traces to, and every assertion is annotated SPECIFIED (it traces to SHALL text
or to a scenario in the delta spec) or DERIVED (it traces to that change's
`design.md` or `tasks.md`, or is a guard no scenario states). See that change's
`test-plan.md` for the scenario-to-test mapping, the baseline, the scenarios
deliberately left uncovered, and the obsolete-test search.

Why this suite and not another
------------------------------
Every property here is a static read of one committed file --
`platform/docker-compose.yml`: its `services:` block, the comments beside each
service's limit, the `prometheus_rules` config's inline rule file, and the
"Container health" dashboard's inline JSON. AGENTS.md's testing table routes
exactly that to this suite. Nothing here opens a network connection, reads a
credential, spawns a subprocess, a container runtime or a Terraform binary, and
it imports nothing beyond the standard library and PyYAML, which
`.github/requirements-ci.txt` already pins.

What no assertion here establishes
----------------------------------
Not that the kernel kills a process inside the service that exceeds its limit
rather than inside another container, not that the container is restarted, and
not that the near-limit alert fires or stays silent at runtime. Those need a
live host; the change's tasks 6.1-6.3 observe them on the deployed stacks, and
nothing here discharges them. A static read can only show that the stack
definition declares what those behaviours rest on.

Why every helper is declared here
---------------------------------
AGENTS.md records that no suite in this repository has a shared test
arrangement, and that a derivation does not import from
`test_ci_configuration.py`, which is a test module. So the locators, the PromQL
selector reader and the byte-value parser below are declared in this file; the
change's `test-plan.md` lists each under "Missing shared arrangement". The
selector reader restates the one in `test_the_container_alert_names_a_container.py`
rather than importing it, for the same reason.

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # or a single test, individually selectable:
    python3 -m unittest \\
        test_platform_services_declare_a_memory_limit.TestEveryServiceDeclaresABoundedMemoryLimit \\
        .test_every_service_declares_a_limit_and_no_swap_beyond_it

Run from the repository root.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Locating the committed stack definition
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
PLATFORM_COMPOSE = ROOT / "platform" / "docker-compose.yml"

RULES_CONFIG = "prometheus_rules"
DASHBOARD_TITLE = "Container health"

# The requirement this change adds and whose name tasks.md 2.2 has the comment
# beside each limit cite.
SIZING_REQUIREMENT = "Shared-Stack Memory Limits Are Sized From Observation"

# DERIVED -- design.md's table and tasks.md 2.1. The values the change sizes
# each service to, in bytes. Not a requirement: the spec requires a limit
# derived from observation, and these are what that derivation produced on
# 2026-11-30. A later resize changes them here too, which is deliberate: the
# test then names the figure that moved.
MIB = 1024 * 1024
EXPECTED_LIMITS = {
    "traefik": 192 * MIB,
    "postgres": 512 * MIB,
    "node-exporter": 64 * MIB,
    "cadvisor": 256 * MIB,
    "postgres-exporter": 64 * MIB,
    "prometheus": 1024 * MIB,
    "alertmanager": 64 * MIB,
    "grafana": 1024 * MIB,
}

# DERIVED -- design.md's sizing rule: "never below 64 MiB".
LIMIT_FLOOR = 64 * MIB

EVIDENCE_DATE = "2026-11-30"


def compose_text(path: Path | None = None) -> str:
    target = PLATFORM_COMPOSE if path is None else path
    if not target.is_file():
        raise AssertionError(f"{target} does not exist")
    return target.read_text(encoding="utf-8")


def compose_document(path: Path | None = None) -> dict:
    document = yaml.safe_load(compose_text(path))
    if not isinstance(document, dict):
        raise AssertionError(f"{path or PLATFORM_COMPOSE} does not parse as a mapping")
    return document


def compose_services(path: Path | None = None) -> dict:
    """The `services:` mapping. An absent or empty one is a failure, not an
    empty result: every per-service assertion would otherwise pass having read
    nothing."""
    services = compose_document(path).get("services")
    if not isinstance(services, dict) or not services:
        raise AssertionError(
            f"{path or PLATFORM_COMPOSE} declares no services, so every memory-limit "
            f"assertion would pass having checked nothing"
        )
    return services


def config_content(name: str, path: Path | None = None) -> str:
    configs = compose_document(path).get("configs")
    definition = configs.get(name) if isinstance(configs, dict) else None
    content = definition.get("content") if isinstance(definition, dict) else None
    return content if isinstance(content, str) else ""


# --------------------------------------------------------------------------
# Reading a Compose byte value
# --------------------------------------------------------------------------

BYTE_VALUE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([bkmg])?b?\s*$", re.IGNORECASE)
UNIT = {"b": 1, "k": 1024, "m": 1024**2, "g": 1024**3}


def byte_value(value: object) -> int | None:
    """A Compose byte value (`512m`, `1g`, `67108864`) in bytes, or None where
    it is absent or not a literal this reader can resolve -- an interpolated
    `${...}`, for instance, which no static read can size."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    match = BYTE_VALUE.match(str(value))
    if match is None:
        return None
    unit = (match.group(2) or "b").lower()
    return int(float(match.group(1)) * UNIT[unit])


def declared_memory_limit(definition: dict) -> object:
    """The memory limit a service declares, in either form Compose honours."""
    if "mem_limit" in definition:
        return definition.get("mem_limit")
    deploy = definition.get("deploy")
    resources = deploy.get("resources") if isinstance(deploy, dict) else None
    limits = resources.get("limits") if isinstance(resources, dict) else None
    return limits.get("memory") if isinstance(limits, dict) else None


def memory_limit_offences(path: Path | None = None) -> list[str]:
    """Every service that declares no memory limit, or allows swap beyond it.

    Under Docker, `memswap_limit` is the limit on memory plus swap. Left unset
    it defaults to twice the memory limit -- swap equal to the limit again --
    and `-1` means unlimited swap. Only a value equal to the memory limit
    allows no swap beyond it.
    """
    offences = []
    for name, definition in sorted(compose_services(path).items()):
        if not isinstance(definition, dict):
            offences.append(f"{name}: definition is not a mapping")
            continue
        raw_limit = declared_memory_limit(definition)
        limit = byte_value(raw_limit)
        if raw_limit is None:
            offences.append(f"{name}: declares no memory limit")
            continue
        if limit is None or limit <= 0:
            offences.append(
                f"{name}: memory limit {raw_limit!r} is not a positive literal size"
            )
            continue
        if "memswap_limit" not in definition:
            offences.append(
                f"{name}: declares no `memswap_limit`, so Docker allows swap equal "
                f"to its {raw_limit} limit again"
            )
            continue
        raw_swap = definition.get("memswap_limit")
        swap = byte_value(raw_swap)
        if swap is None and str(raw_swap).strip() == "-1":
            offences.append(f"{name}: `memswap_limit: -1` allows unlimited swap")
            continue
        if swap is None:
            offences.append(f"{name}: `memswap_limit` {raw_swap!r} is not readable")
            continue
        if swap != limit:
            offences.append(
                f"{name}: `memswap_limit` {raw_swap!r} differs from the memory limit "
                f"{raw_limit!r}, so it allows swap beyond the limit or is invalid"
            )
    return offences


def limit_form_offences(path: Path | None = None) -> list[str]:
    """Services that declare their limit somewhere other than the service-level
    `mem_limit` design.md chose."""
    return [
        name
        for name, definition in sorted(compose_services(path).items())
        if not isinstance(definition, dict) or "mem_limit" not in definition
    ]


def limit_disagreements(
    expected: dict[str, int] | None = None, path: Path | None = None
) -> list[str]:
    expected = EXPECTED_LIMITS if expected is None else expected
    services = compose_services(path)
    offences = []
    for name, want in sorted(expected.items()):
        definition = services.get(name)
        if not isinstance(definition, dict):
            offences.append(f"{name}: not a service in the stack")
            continue
        got = byte_value(declared_memory_limit(definition))
        if got != want:
            offences.append(
                f"{name}: limit {declared_memory_limit(definition)!r} "
                f"({got} bytes), expected {want // MIB} MiB"
            )
    return offences


def limits_below_floor(path: Path | None = None) -> list[str]:
    offences = []
    for name, definition in sorted(compose_services(path).items()):
        got = byte_value(declared_memory_limit(definition)) if isinstance(definition, dict) else None
        if got is not None and got < LIMIT_FLOOR:
            offences.append(f"{name}: {got // MIB} MiB")
    return offences


RESTARTING_POLICIES = {"always", "unless-stopped"}


def restarts_after_its_main_process_dies(definition: dict) -> bool:
    restart = str(definition.get("restart") or "").strip()
    if restart in RESTARTING_POLICIES or restart.startswith("on-failure"):
        return True
    deploy = definition.get("deploy")
    policy = deploy.get("restart_policy") if isinstance(deploy, dict) else None
    condition = policy.get("condition") if isinstance(policy, dict) else None
    return condition in {"any", "on-failure"}


def services_with_no_restart_policy(path: Path | None = None) -> list[str]:
    return [
        name
        for name, definition in sorted(compose_services(path).items())
        if not isinstance(definition, dict)
        or not restarts_after_its_main_process_dies(definition)
    ]


# --------------------------------------------------------------------------
# Reading the comment beside each limit
#
# YAML parsing drops comments, so this reads the raw text. "Beside" is taken
# to mean the run of comment lines immediately above the `mem_limit` /
# `memswap_limit` pair, plus any inline comment on either line -- an
# assumption recorded in the change's test-plan.md.
# --------------------------------------------------------------------------

TOP_LEVEL_SERVICES = re.compile(r"^services\s*:\s*(#.*)?$")
INLINE_COMMENT = re.compile(r"\s#\s?(.*)$")
ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
MEMORY_FIGURE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:KiB|MiB|GiB|KB|MB|GB|[KMG])\b", re.IGNORECASE
)


def services_section(text: str) -> list[str]:
    lines = text.splitlines()
    start = next(
        (index for index, line in enumerate(lines) if TOP_LEVEL_SERVICES.match(line)),
        None,
    )
    if start is None:
        raise AssertionError("the stack definition has no top-level `services:` line")
    end = next(
        (
            index
            for index in range(start + 1, len(lines))
            if lines[index]
            and not lines[index][0].isspace()
            and not lines[index].startswith("#")
        ),
        len(lines),
    )
    return lines[start + 1 : end]


def service_blocks(text: str) -> dict[str, list[str]]:
    """Each service's raw lines, keyed by service name."""
    body = services_section(text)
    indent = None
    for line in body:
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            indent = len(line) - len(line.lstrip(" "))
            break
    if indent is None:
        return {}
    key = re.compile(r"^ {%d}([A-Za-z0-9_.-]+)\s*:" % indent)
    blocks: dict[str, list[str]] = {}
    current = None
    for line in body:
        match = key.match(line)
        if match:
            current = match.group(1)
            blocks[current] = []
            continue
        if current is not None:
            blocks[current].append(line)
    return blocks


def _key_line(lines: list[str], key: str) -> int | None:
    pattern = re.compile(r"^\s*%s\s*:" % re.escape(key))
    return next((i for i, line in enumerate(lines) if pattern.match(line)), None)


def limit_comment(lines: list[str]) -> str | None:
    """The comment beside a service's limit, or None where it declares no
    `mem_limit` line to be beside."""
    limit_at = _key_line(lines, "mem_limit")
    if limit_at is None:
        return None
    swap_at = _key_line(lines, "memswap_limit")
    pair = [limit_at] + ([swap_at] if swap_at is not None and abs(swap_at - limit_at) == 1 else [])
    collected = []
    index = min(pair) - 1
    while index >= 0 and lines[index].strip().startswith("#"):
        collected.insert(0, lines[index].strip().lstrip("#").strip())
        index -= 1
    for at in pair:
        match = INLINE_COMMENT.search(lines[at])
        if match:
            collected.append(match.group(1).strip())
    return " ".join(collected)


def evidence_offences(path: Path | None = None) -> list[str]:
    """SPECIFIED shape: every service's limit has a comment beside it carrying
    a figure and the date it was read."""
    offences = []
    blocks = service_blocks(compose_text(path))
    for name in sorted(compose_services(path)):
        comment = limit_comment(blocks.get(name, []))
        if comment is None:
            offences.append(f"{name}: no `mem_limit` line to record evidence beside")
            continue
        if not comment:
            offences.append(f"{name}: no comment beside its limit")
            continue
        if not MEMORY_FIGURE.search(comment):
            offences.append(f"{name}: the comment beside its limit records no figure")
        if not ISO_DATE.search(comment):
            offences.append(
                f"{name}: the comment beside its limit does not say when its "
                f"figure was read"
            )
    return offences


def evidence_detail_offences(path: Path | None = None) -> list[str]:
    """DERIVED shape, from tasks.md 2.2: the figures are the 2026-11-30 reading,
    there are at least two (both hosts' peaks, or PostgreSQL's arithmetic), and
    PostgreSQL's names the configuration it was derived from."""
    offences = []
    blocks = service_blocks(compose_text(path))
    for name in sorted(compose_services(path)):
        comment = limit_comment(blocks.get(name, [])) or ""
        if EVIDENCE_DATE not in comment:
            offences.append(f"{name}: does not record the {EVIDENCE_DATE} reading")
        if len(MEMORY_FIGURE.findall(comment)) < 2:
            offences.append(f"{name}: records fewer than two figures")
        if name == "postgres" and "shared_buffers" not in comment:
            offences.append(f"{name}: does not name the configuration it was sized from")
    return offences


# --------------------------------------------------------------------------
# Reading the alert rules
# --------------------------------------------------------------------------

WORKING_SET_METRIC = "container_memory_working_set_bytes"
LIMIT_METRIC = "container_spec_memory_limit_bytes"
USAGE_METRIC = "container_memory_usage_bytes"
CONTAINER_NAME_LABEL = "name"

NEAR_LIMIT_ALERT = "ContainerNearMemoryLimit"

IDENTIFIER = re.compile(r"[A-Za-z_:][A-Za-z0-9_:]*")
GROUPING_KEYWORDS = frozenset({"by", "without", "on", "ignoring", "group_left", "group_right"})
NOT_A_METRIC = GROUPING_KEYWORDS | frozenset(
    {
        "sum", "min", "max", "avg", "group", "count", "count_values", "topk",
        "bottomk", "quantile", "stddev", "stdvar", "and", "or", "unless",
        "bool", "offset", "atan2",
    }
)
MATCHER = re.compile(
    r'^(?P<label>[A-Za-z_][A-Za-z0-9_]*)\s*(?P<op>=~|!~|!=|=)\s*'
    r'(?P<quote>["\'`])(?P<value>.*)(?P=quote)$',
    re.DOTALL,
)
IMMEDIATE_DURATION = re.compile(r"0+(?:[smhdwy]|ms)?")


def rules_content(path: Path | None = None) -> str:
    """The rule file Prometheus loads: the config's content with Compose's
    `$$` escaping undone. An absent or empty config is a failure."""
    content = config_content(RULES_CONFIG, path)
    if not content.strip():
        raise AssertionError(
            f"the stack declares no `{RULES_CONFIG}` content, so every alert "
            f"assertion would pass having read nothing"
        )
    return content.replace("$$", "$")


def alerting_rules(path: Path | None = None) -> list[dict]:
    document = yaml.safe_load(rules_content(path))
    groups = document.get("groups") if isinstance(document, dict) else None
    if not isinstance(groups, list) or not groups:
        raise AssertionError(f"the `{RULES_CONFIG}` content declares no rule groups")
    found = [
        rule
        for group in groups
        if isinstance(group, dict) and isinstance(group.get("rules"), list)
        for rule in group["rules"]
        if isinstance(rule, dict) and rule.get("alert")
    ]
    if not found:
        raise AssertionError(f"the `{RULES_CONFIG}` content declares no alert")
    return found


def expression(rule: dict) -> str:
    return " ".join(str(rule.get("expr") or "").split())


def annotations_text(rule: dict) -> str:
    return " ".join(yaml.safe_dump(rule.get("annotations") or {}, sort_keys=False).split())


def _skip_quoted(text: str, start: int) -> int:
    quote = text[start]
    index = start + 1
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text[index] == quote:
            return index + 1
        index += 1
    return len(text)


def _skip_group(text: str, start: int, opening: str, closing: str) -> int:
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char in "\"'`":
            index = _skip_quoted(text, index)
            continue
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(text)


def metric_selectors(expr: str) -> list[dict]:
    """Every metric selector in a PromQL expression, as
    `{"metric", "matchers"}`: function names, grouping label lists, operators,
    ranges and string contents are passed over."""
    selectors: list[dict] = []
    index = 0
    length = len(expr)
    while index < length:
        char = expr[index]
        if char in "\"'`":
            index = _skip_quoted(expr, index)
            continue
        if char == "[":
            index = _skip_group(expr, index, "[", "]")
            continue
        if char == "{":
            end = _skip_group(expr, index, "{", "}")
            selectors.append({"metric": "", "matchers": expr[index:end]})
            index = end
            continue
        match = IDENTIFIER.match(expr, index)
        if not match:
            index += 1
            continue
        name = match.group(0)
        if index and (expr[index - 1].isalnum() or expr[index - 1] in "._"):
            index = match.end()
            continue
        after = match.end()
        while after < length and expr[after].isspace():
            after += 1
        if name in GROUPING_KEYWORDS and after < length and expr[after] == "(":
            index = _skip_group(expr, after, "(", ")")
            continue
        if after < length and expr[after] == "(":
            index = match.end()
            continue
        if name in NOT_A_METRIC:
            index = match.end()
            continue
        if after < length and expr[after] == "{":
            end = _skip_group(expr, after, "{", "}")
            selectors.append({"metric": name, "matchers": expr[after:end]})
            index = end
            continue
        selectors.append({"metric": name, "matchers": ""})
        index = match.end()
    return selectors


def _split_matchers(matchers: str) -> list[str]:
    inner = matchers.strip()
    if inner.startswith("{"):
        inner = inner[1:]
    if inner.endswith("}"):
        inner = inner[:-1]
    parts: list[str] = []
    current: list[str] = []
    index = 0
    while index < len(inner):
        char = inner[index]
        if char in "\"'`":
            end = _skip_quoted(inner, index)
            current.append(inner[index:end])
            index = end
            continue
        if char == ",":
            parts.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


def restricts_to_a_named_container(matchers: str) -> bool:
    """Whether a selector's matchers admit no series with an empty `name`.
    An unreadable matcher counts as not restricting: unchecked is not
    satisfied."""
    for part in _split_matchers(matchers):
        match = MATCHER.match(part)
        if match is None or match.group("label") != CONTAINER_NAME_LABEL:
            continue
        operator, value = match.group("op"), match.group("value")
        if operator == "!=" and value == "":
            return True
        if operator == "=" and value != "":
            return True
        if operator in {"=~", "!~"}:
            try:
                matches_empty = re.fullmatch(value, "") is not None
            except re.error:
                continue
            if (operator == "=~") != matches_empty:
                return True
    return False


def near_limit_rules(path: Path | None = None) -> list[dict]:
    """Every alert rule comparing a container's working set with its limit --
    located by the two series it reads, not by its name, so a rename does not
    take the check with it."""
    found = []
    for rule in alerting_rules(path):
        metrics = {selector["metric"] for selector in metric_selectors(expression(rule))}
        if WORKING_SET_METRIC in metrics and LIMIT_METRIC in metrics:
            found.append(rule)
    return found


def duration_is_immediate(rule: dict) -> bool:
    value = "" if rule.get("for") is None else str(rule.get("for")).strip()
    return not value or IMMEDIATE_DURATION.fullmatch(value) is not None


COMPARISON = re.compile(r"(?<![=!<>])>=?\s*(?:bool\s+)?(\d*\.?\d+(?:e[-+]?\d+)?)(?![\w.])")


def fraction_thresholds(rule: dict) -> list[float]:
    """Constants the rule compares something greater than, strictly between 0
    and 1 -- a fraction of the limit, short of the limit itself."""
    return [
        value
        for value in (float(text) for text in COMPARISON.findall(expression(rule)))
        if 0 < value < 1
    ]


FILTERED_LIMIT = re.compile(
    r"\(\s*%s\s*(?:\{[^}]*\})?\s*(?:>|!=)\s*0(?![\d.])\s*\)" % LIMIT_METRIC
)


def unfiltered_limit_selectors(rule: dict) -> int:
    """How many times the rule reads the limit series without first dropping
    its zero -- cAdvisor's report for a container with no limit."""
    expr = expression(rule)
    reads = sum(1 for s in metric_selectors(expr) if s["metric"] == LIMIT_METRIC)
    return reads - len(FILTERED_LIMIT.findall(expr))


MATCHING_CLAUSE = re.compile(r"\b(on|ignoring)\s*\(([^)]*)\)")


def matching_drops_the_name(rule: dict) -> bool:
    """Whether the rule's vector matching strips the `name` label, which would
    leave the alert unable to name its container."""
    for keyword, labels in MATCHING_CLAUSE.findall(expression(rule)):
        names = {label.strip() for label in labels.split(",") if label.strip()}
        if keyword == "on" and CONTAINER_NAME_LABEL not in names:
            return True
        if keyword == "ignoring" and CONTAINER_NAME_LABEL in names:
            return True
    return False


# --------------------------------------------------------------------------
# Reading the "Container health" dashboard
# --------------------------------------------------------------------------


def _parse_dashboard(content: str) -> object:
    text = content.replace("$$", "$")
    try:
        return json.loads(text)
    except ValueError:
        try:
            return yaml.safe_load(text)
        except yaml.YAMLError:
            return None


def container_health_dashboards(path: Path | None = None) -> list[dict]:
    """Every inline config whose content is a dashboard titled "Container
    health" -- located by title, so the config's own name is not a
    constraint."""
    configs = compose_document(path).get("configs")
    found = []
    for definition in (configs or {}).values() if isinstance(configs, dict) else []:
        content = definition.get("content") if isinstance(definition, dict) else None
        if not isinstance(content, str):
            continue
        document = _parse_dashboard(content)
        if isinstance(document, dict) and document.get("title") == DASHBOARD_TITLE:
            found.append(document)
    return found


def all_panels(container: dict) -> list[dict]:
    panels = []
    for panel in container.get("panels") or []:
        if isinstance(panel, dict):
            panels.append(panel)
            panels.extend(all_panels(panel))
    return panels


def panel_targets(panel: dict) -> list[dict]:
    return [target for target in panel.get("targets") or [] if isinstance(target, dict)]


def reads(target: dict, metric: str) -> list[dict]:
    return [s for s in metric_selectors(" ".join(str(target.get("expr") or "").split())) if s["metric"] == metric]


def memory_panels(path: Path | None = None) -> list[dict]:
    dashboards = container_health_dashboards(path)
    if len(dashboards) != 1:
        raise AssertionError(
            f"expected exactly one inline dashboard titled {DASHBOARD_TITLE!r}, "
            f"found {len(dashboards)}"
        )
    return [
        panel
        for panel in all_panels(dashboards[0])
        if any(reads(target, USAGE_METRIC) for target in panel_targets(panel))
    ]


def memory_panel_offences(path: Path | None = None) -> list[str]:
    """What the memory panel lacks of design.md's Dashboard section: a
    working-set series and a limit series beside usage, each legended by
    container name."""
    panels = memory_panels(path)
    if not panels:
        return [f"no panel on {DASHBOARD_TITLE!r} plots `{USAGE_METRIC}`"]
    offences = []
    for panel in panels:
        title = panel.get("title")
        targets = panel_targets(panel)

        def legend(target: dict) -> str:
            return str(target.get("legendFormat") or "")

        working = [
            t for t in targets
            if any(restricts_to_a_named_container(s["matchers"]) for s in reads(t, WORKING_SET_METRIC))
        ]
        if not any("{{name}}" in legend(t) and "working set" in legend(t) for t in working):
            offences.append(
                f"{title}: no `{WORKING_SET_METRIC}{{name!=\"\"}}` series legended "
                f"`{{{{name}}}} working set`"
            )
        limit_expr = re.compile(r"%s\s*(?:\{[^}]*\})?\s*(?:>|!=)\s*0(?![\d.])" % LIMIT_METRIC)
        limits = [
            t for t in targets
            if any(restricts_to_a_named_container(s["matchers"]) for s in reads(t, LIMIT_METRIC))
            and limit_expr.search(" ".join(str(t.get("expr") or "").split()))
        ]
        if not any("{{name}}" in legend(t) and "limit" in legend(t) for t in limits):
            offences.append(
                f"{title}: no `{LIMIT_METRIC}{{name!=\"\"}} > 0` series legended "
                f"`{{{{name}}}} limit`"
            )
        usage = [t for t in targets if reads(t, USAGE_METRIC)]
        if not any("{{name}}" in legend(t) and "usage" in legend(t) for t in usage):
            offences.append(f"{title}: the usage series is not legended `{{{{name}}}} usage`")
    return offences


# --------------------------------------------------------------------------
# Shared-Stack Services Declare a Memory Limit
# --------------------------------------------------------------------------


class TestEveryServiceDeclaresABoundedMemoryLimit(unittest.TestCase):
    """ADDED requirement: Shared-Stack Services Declare a Memory Limit --
    scenario "Every shared-stack service declares a bounded memory limit", and
    "A newly added shared-stack service declares a memory limit", which the
    same assertion covers because it is stated over every service rather than
    over an enumerated list."""

    def test_every_service_declares_a_limit_and_no_swap_beyond_it(self) -> None:
        """SPECIFIED -- "every service in it SHALL declare a memory limit, and
        SHALL declare no swap allowance beyond that limit"."""
        offences = memory_limit_offences()
        self.assertEqual(
            [],
            offences,
            f"these shared-stack services can take the host's memory, or move "
            f"their excess into its shared swap: {offences}",
        )

    def test_every_limit_is_declared_as_a_service_level_mem_limit(self) -> None:
        """DERIVED -- design.md, "Compose attributes": `mem_limit` paired with
        `memswap_limit`, `deploy.resources.limits.memory` rejected because it
        has no swap counterpart under `deploy:`."""
        self.assertEqual([], limit_form_offences())


class TestAServiceExceedingItsLimitDoesNotStarveTheHost(unittest.TestCase):
    """ADDED requirement: Shared-Stack Services Declare a Memory Limit --
    scenario "A platform service exceeding its limit does not starve the
    host".

    DELIBERATELY UNTESTED HERE: that the kernel kills a process inside that
    service and not another container, and that the service is restarted.
    Both need a live host; tasks.md 6.2 provokes them on staging. What a
    static read can show is the definition those behaviours rest on: the
    bound and the no-swap pair (the class above), and a restart policy that
    brings the service back when its main process is the one killed (below).
    """

    def test_every_service_restarts_when_its_main_process_is_killed(self) -> None:
        """DERIVED -- the scenario's AND: "the service SHALL be restarted under
        its restart policy". That presupposes a policy that restarts after a
        kill; `no`, or none, would leave an OOM-killed service down."""
        offences = services_with_no_restart_policy()
        self.assertEqual(
            [],
            offences,
            f"these services declare no restart policy that brings them back after "
            f"an out-of-memory kill of their main process: {offences}",
        )


# --------------------------------------------------------------------------
# Shared-Stack Memory Limits Are Sized From Observation
# --------------------------------------------------------------------------


class TestALimitsEvidenceIsRecordedBesideIt(unittest.TestCase):
    """ADDED requirement: Shared-Stack Memory Limits Are Sized From
    Observation -- scenario "A limit's evidence is recorded beside it".

    That the figures are TRUE -- that they are what the hosts' Prometheus
    reported -- is not checkable here; design.md records the reading."""

    def test_every_limit_has_a_figure_and_its_date_beside_it(self) -> None:
        """SPECIFIED -- "the observed peak or the configuration it was derived
        from, and when that was read, SHALL be recorded beside it". The date is
        read as ISO 8601, which is a DERIVED constraint on its form."""
        offences = evidence_offences()
        self.assertEqual(
            [],
            offences,
            f"these limits carry no evidence a later resize could start from: "
            f"{offences}",
        )

    def test_every_comment_records_the_reading_this_change_sized_from(self) -> None:
        """DERIVED -- tasks.md 2.2: both hosts' peaks read on 2026-11-30, and
        for PostgreSQL the configuration arithmetic."""
        self.assertEqual([], evidence_detail_offences())

    def test_the_stack_cites_the_requirement_its_limits_are_sized_under(self) -> None:
        """DERIVED -- tasks.md 2.2: the comments cite this requirement by name,
        in the form AGENTS.md's citation table requires."""
        section = "\n".join(services_section(compose_text()))
        # assertTrue rather than assertIn: a failing assertIn prints the whole
        # services section, which is the implementation under test.
        for cited in (SIZING_REQUIREMENT, "openspec/specs/iac-platform-services/spec.md"):
            with self.subTest(cited=cited):
                self.assertTrue(
                    cited in section,
                    f"the services section does not cite {cited!r}",
                )

    def test_each_limit_is_the_size_the_change_derived(self) -> None:
        """DERIVED -- design.md's table and tasks.md 2.1. The requirement says
        a limit is derived from observation; these are the values that
        derivation produced."""
        offences = limit_disagreements()
        self.assertEqual([], offences, f"limits differing from design.md: {offences}")

    def test_no_limit_is_below_the_sizing_floor(self) -> None:
        """DERIVED -- design.md's sizing rule, "never below 64 MiB", which binds
        a service added later as much as the eight sized now."""
        self.assertEqual([], limits_below_floor())


# --------------------------------------------------------------------------
# Metrics-Based Alerting Covers Host and Service Health (MODIFIED)
# --------------------------------------------------------------------------


class TestAContainerApproachingItsMemoryLimitTriggersAnAlert(unittest.TestCase):
    """MODIFIED requirement: Metrics-Based Alerting Covers Host and Service
    Health -- scenario "A container approaching its memory limit triggers an
    alert", and the requirement's added list item, "a container approaching
    its memory limit".

    Static only: that Prometheus evaluates the rule and that a notification
    reaches Slack is tasks.md 6.2."""

    def _rules(self) -> list[dict]:
        rules = near_limit_rules()
        self.assertTrue(
            rules,
            f"no alert rule compares `{WORKING_SET_METRIC}` with `{LIMIT_METRIC}`, "
            f"so a container approaching its limit raises nothing until it is "
            f"killed. The rules that exist are "
            f"{sorted(str(rule.get('alert')) for rule in alerting_rules())}",
        )
        return rules

    def test_an_alert_compares_working_set_with_the_declared_limit(self) -> None:
        """SPECIFIED -- "its memory working set above the configured fraction
        of that limit"."""
        self._rules()

    def test_that_alert_fires_at_a_fraction_short_of_the_limit(self) -> None:
        """SPECIFIED -- "above the configured fraction of that limit" and
        "before the limit is reached". Read as a comparison against a constant
        strictly between 0 and 1; a percentage form would fail this, which is
        a DERIVED constraint on form."""
        for rule in self._rules():
            with self.subTest(alert=str(rule.get("alert"))):
                self.assertTrue(
                    fraction_thresholds(rule),
                    f"{rule.get('alert')} compares against no fraction of the "
                    f"limit: {expression(rule)}",
                )

    def test_that_alert_waits_for_a_sustained_period(self) -> None:
        """SPECIFIED -- "for a sustained period"."""
        for rule in self._rules():
            with self.subTest(alert=str(rule.get("alert"))):
                self.assertFalse(
                    duration_is_immediate(rule),
                    f"{rule.get('alert')} fires on its first evaluation",
                )

    def test_that_alert_names_the_container(self) -> None:
        """SPECIFIED -- "an alert SHALL fire identifying that container by
        name"."""
        for rule in self._rules():
            with self.subTest(alert=str(rule.get("alert"))):
                self.assertIn(
                    f"labels.{CONTAINER_NAME_LABEL}",
                    annotations_text(rule),
                    f"{rule.get('alert')}'s annotations name no container",
                )

    def test_its_vector_matching_keeps_the_name_it_reports(self) -> None:
        """DERIVED -- design.md: a one-to-one match `on (...)` keeps only the
        listed labels, so matching on `id` alone strips `name` and the summary
        renders empty. The annotation check above cannot see that."""
        for rule in self._rules():
            with self.subTest(alert=str(rule.get("alert"))):
                self.assertFalse(
                    matching_drops_the_name(rule),
                    f"{rule.get('alert')} matches its two series in a way that drops "
                    f"`{CONTAINER_NAME_LABEL}`: {expression(rule)}",
                )

    def test_every_series_it_reads_identifies_a_container(self) -> None:
        """SPECIFIED -- the requirement's "An alert rule whose subject is a
        container SHALL select only series that identify one", applied to the
        new rule."""
        for rule in self._rules():
            for selector in metric_selectors(expression(rule)):
                with self.subTest(alert=str(rule.get("alert")), metric=selector["metric"]):
                    self.assertTrue(
                        restricts_to_a_named_container(selector["matchers"]),
                        f"{selector['metric']}{selector['matchers'] or '{}'} admits "
                        f"control groups that are not containers",
                    )

    def test_the_rule_is_the_one_design_md_gives(self) -> None:
        """DERIVED -- design.md's "Near-limit alert": named
        `ContainerNearMemoryLimit`, threshold 0.9, held 15 minutes, severity
        warning."""
        rules = {str(rule.get("alert")): rule for rule in self._rules()}
        self.assertIn(NEAR_LIMIT_ALERT, rules)
        rule = rules[NEAR_LIMIT_ALERT]
        self.assertIn(0.9, fraction_thresholds(rule))
        self.assertEqual("15m", str(rule.get("for")).strip())
        self.assertEqual("warning", (rule.get("labels") or {}).get("severity"))


class TestAContainerWithNoMemoryLimitRaisesNoNearLimitAlert(unittest.TestCase):
    """MODIFIED requirement: Metrics-Based Alerting Covers Host and Service
    Health -- scenario "A container with no memory limit raises no near-limit
    alert".

    The scenario states an outcome at runtime; a static read can only show
    the mechanism design.md gives for it. cAdvisor reports an unlimited
    container's limit as 0, and dividing by 0 yields +Inf, which exceeds any
    threshold -- so the limit series must lose its zeros before the division.
    That form is DERIVED from design.md; the runtime silence is tasks.md 6.3.
    """

    def test_the_limit_series_drops_unlimited_containers_before_the_division(self) -> None:
        """DERIVED -- design.md: "`> 0` filter is load-bearing", read as a
        parenthesised `(limit{...} > 0)` (or `!= 0`) at every read of the
        limit series. Unparenthesised, `> 0` binds to the whole quotient."""
        rules = near_limit_rules()
        self.assertTrue(rules, f"no alert rule reads `{LIMIT_METRIC}` at all")
        for rule in rules:
            with self.subTest(alert=str(rule.get("alert"))):
                self.assertEqual(
                    0,
                    unfiltered_limit_selectors(rule),
                    f"{rule.get('alert')} divides by `{LIMIT_METRIC}` without first "
                    f"dropping its zero, so every container with no limit fires it: "
                    f"{expression(rule)}",
                )


class TestTheContainerHealthDashboardShowsEachLimit(unittest.TestCase):
    """No scenario. DERIVED throughout -- proposal.md's "The 'Container
    health' dashboard shows each limited container's limit beside its working
    set and usage", and design.md's Dashboard section."""

    def test_the_memory_panel_plots_working_set_limit_and_usage(self) -> None:
        offences = memory_panel_offences()
        self.assertEqual([], offences, f"the memory panel lacks: {offences}")


# --------------------------------------------------------------------------
# Discrimination: each check above, run over material it is meant to reject
# --------------------------------------------------------------------------

GOOD_COMMENT = (
    "    # Sized 2026-11-30 from working-set peaks: production 50 MiB, staging 81 MiB.\n"
    "    # openspec/specs/iac-platform-services/spec.md, "
    f"\"{SIZING_REQUIREMENT}\".\n"
)


def service_block(
    *,
    limit: str | None = "192m",
    swap: str | None = "192m",
    comment: str = GOOD_COMMENT,
    restart: str | None = "unless-stopped",
    extra: str = "",
) -> str:
    lines = "    image: example.invalid/service:1\n"
    if restart is not None:
        lines += f"    restart: {restart}\n"
    lines += extra
    lines += comment
    if limit is not None:
        lines += f"    mem_limit: {limit}\n"
    if swap is not None:
        lines += f"    memswap_limit: {swap}\n"
    return lines


RULE_EXPR = (
    'container_memory_working_set_bytes{name!=""} '
    '/ on (id, name) (container_spec_memory_limit_bytes{name!=""} > 0) > 0.9'
)


def rules_config(expr: str = RULE_EXPR, rule_for: str = "15m", summary: str | None = None) -> str:
    summary = "Container {{ $labels.name }} is near its memory limit" if summary is None else summary
    document = {
        "groups": [
            {
                "name": "platform",
                "rules": [
                    {
                        "alert": NEAR_LIMIT_ALERT,
                        "expr": expr,
                        "for": rule_for,
                        "labels": {"severity": "warning"},
                        "annotations": {"summary": summary},
                    }
                ],
            }
        ]
    }
    return yaml.safe_dump(document, sort_keys=False).replace("$", "$$")


def dashboard_config(targets: list[dict] | None = None, title: str = DASHBOARD_TITLE) -> str:
    if targets is None:
        targets = [
            {"expr": 'sum by (name) (container_memory_usage_bytes{name!=""})', "legendFormat": "{{name}} usage"},
            {"expr": 'sum by (name) (container_memory_working_set_bytes{name!=""})', "legendFormat": "{{name}} working set"},
            {"expr": 'container_spec_memory_limit_bytes{name!=""} > 0', "legendFormat": "{{name}} limit"},
        ]
    return json.dumps(
        {"title": title, "panels": [{"type": "row", "panels": [{"title": "Memory", "targets": targets}]}]},
        indent=2,
    )


class TestTheseChecksDiscriminate(unittest.TestCase):
    """Every check above would pass identically over helpers that read
    nothing, and the committed file is the only material they otherwise see.
    These run the same helpers over throwaway stack definitions differing from
    a satisfying one in one property, and assert the verdict differs. Fixtures
    are built from scratch rather than copied from the committed file."""

    def write(self, services: dict[str, str], configs: dict[str, str] | None = None) -> Path:
        text = "services:\n"
        for name, block in services.items():
            text += f"  {name}:\n{block}"
        if configs:
            text += "configs:\n"
            for name, content in configs.items():
                indented = "".join(f"      {line}\n" for line in content.splitlines())
                text += f"  {name}:\n    content: |\n{indented}"
        directory = Path(tempfile.mkdtemp(prefix="memory-limit-fixture-"))
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        path = directory / "docker-compose.yml"
        path.write_text(text, encoding="utf-8")
        return path

    # -- Shared-Stack Services Declare a Memory Limit ------------------------

    def test_a_bounded_service_is_accepted(self) -> None:
        """DERIVED -- the converse, without which a helper rejecting
        everything would satisfy every discriminator below."""
        path = self.write({"alpha": service_block(), "beta": service_block(limit="1g", swap="1024m")})
        self.assertEqual([], memory_limit_offences(path))
        self.assertEqual([], limit_form_offences(path))
        self.assertEqual([], evidence_offences(path))
        self.assertEqual([], services_with_no_restart_policy(path))

    def test_a_service_added_with_no_limit_is_caught(self) -> None:
        """SPECIFIED -- "A newly added shared-stack service declares a memory
        limit": one new service with no limit beside bounded ones."""
        path = self.write({"alpha": service_block(), "newcomer": service_block(limit=None, swap=None)})
        offences = memory_limit_offences(path)
        self.assertEqual(1, len(offences), offences)
        self.assertIn("newcomer", offences[0])

    def test_swap_beyond_the_limit_is_caught_in_every_form(self) -> None:
        """SPECIFIED -- "no swap allowance beyond that limit": `memswap_limit`
        absent (Docker then allows swap equal to the limit), unlimited, or
        larger."""
        for swap in (None, "-1", "384m"):
            with self.subTest(swap=swap):
                path = self.write({"alpha": service_block(swap=swap)})
                self.assertEqual(1, len(memory_limit_offences(path)))

    def test_a_limit_in_the_deploy_section_is_a_limit_but_not_the_chosen_form(self) -> None:
        """SPECIFIED half: the requirement does not name the attribute, so a
        `deploy.resources.limits.memory` limit with no swap beyond it
        satisfies it. DERIVED half: design.md's chosen form rejects it."""
        extra = "    deploy:\n      resources:\n        limits:\n          memory: 192m\n"
        path = self.write({"alpha": service_block(limit=None, extra=extra)})
        self.assertEqual([], memory_limit_offences(path))
        self.assertEqual(["alpha"], limit_form_offences(path))

    def test_an_unreadable_or_zero_limit_is_caught(self) -> None:
        """DERIVED -- an interpolated value cannot be sized by a static read,
        and a zero is no bound."""
        for limit in ("${PLATFORM_LIMIT}", "0"):
            with self.subTest(limit=limit):
                path = self.write({"alpha": service_block(limit=f'"{limit}"', swap=f'"{limit}"')})
                self.assertEqual(1, len(memory_limit_offences(path)))

    def test_byte_values_are_read_in_every_unit_compose_accepts(self) -> None:
        """DERIVED -- the reader is this module's machinery for equality of
        limit and swap; `1g` and `1024m` must compare equal."""
        cases = {"64m": 64 * MIB, "1g": 1024 * MIB, "1024M": 1024 * MIB, "65536k": 64 * MIB, 67108864: 64 * MIB, "64mb": 64 * MIB}
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(expected, byte_value(raw))

    def test_a_service_that_would_stay_down_after_a_kill_is_caught(self) -> None:
        """DERIVED -- the discriminating half of the restart-policy check."""
        for restart in (None, "no", '"no"'):
            with self.subTest(restart=restart):
                path = self.write({"alpha": service_block(restart=restart)})
                self.assertEqual(["alpha"], services_with_no_restart_policy(path))

    # -- Shared-Stack Memory Limits Are Sized From Observation ---------------

    def test_a_limit_with_no_evidence_beside_it_is_caught(self) -> None:
        """SPECIFIED -- the scenario's discriminating half: no comment, a
        comment with no figure, a comment with no date, and evidence placed
        somewhere other than beside the limit."""
        cases = {
            "no comment": service_block(comment=""),
            "no figure": service_block(comment="    # Sized from observation on 2026-11-30.\n"),
            "no date": service_block(comment="    # Peak 81 MiB on staging.\n"),
            "not beside it": "    # Sized 2026-11-30 from a peak of 81 MiB.\n" + service_block(comment=""),
        }
        for case, block in cases.items():
            with self.subTest(case=case):
                path = self.write({"alpha": block})
                self.assertTrue(evidence_offences(path), case)

    def test_an_inline_comment_counts_as_beside_the_limit(self) -> None:
        """DERIVED -- the converse for the other placement accepted."""
        block = (
            "    image: example.invalid/service:1\n"
            "    mem_limit: 192m  # peak 81 MiB, read 2026-11-30\n"
            "    memswap_limit: 192m\n"
        )
        path = self.write({"alpha": block})
        self.assertEqual([], evidence_offences(path))

    def test_evidence_detail_is_checked(self) -> None:
        """DERIVED -- the discriminating half of tasks.md 2.2's detail: a
        different date, one figure only, and PostgreSQL's comment naming no
        configuration."""
        path = self.write(
            {
                "alpha": service_block(comment="    # Peak 81 MiB, read 2026-10-01.\n"),
                "postgres": service_block(),
            }
        )
        offences = evidence_detail_offences(path)
        self.assertEqual(3, len(offences), offences)
        good = self.write({"alpha": service_block()})
        self.assertEqual([], evidence_detail_offences(good))

    def test_a_limit_differing_from_the_design_is_caught(self) -> None:
        """DERIVED -- the discriminating half of the exact-value check."""
        path = self.write({"alpha": service_block(limit="256m", swap="256m"), "beta": service_block()})
        offences = limit_disagreements({"alpha": 192 * MIB, "beta": 192 * MIB, "gamma": 64 * MIB}, path)
        self.assertEqual(2, len(offences), offences)
        self.assertEqual([], limit_disagreements({"beta": 192 * MIB}, path))

    def test_a_limit_below_the_floor_is_caught(self) -> None:
        """DERIVED -- the discriminating half of the floor check."""
        path = self.write({"alpha": service_block(limit="32m", swap="32m"), "beta": service_block(limit="64m", swap="64m")})
        self.assertEqual(["alpha: 32 MiB"], limits_below_floor(path))

    # -- the near-limit alert ------------------------------------------------

    def rules_fixture(self, **kwargs: str) -> Path:
        return self.write({"prometheus": service_block()}, {RULES_CONFIG: rules_config(**kwargs)})

    def test_the_rule_design_md_gives_is_accepted(self) -> None:
        """DERIVED -- the converse, for every rule check."""
        rules = near_limit_rules(self.rules_fixture())
        self.assertEqual(1, len(rules))
        rule = rules[0]
        self.assertEqual([0.9], fraction_thresholds(rule))
        self.assertFalse(duration_is_immediate(rule))
        self.assertIn("labels.name", annotations_text(rule))
        self.assertFalse(matching_drops_the_name(rule))
        self.assertEqual(0, unfiltered_limit_selectors(rule))
        self.assertTrue(all(restricts_to_a_named_container(s["matchers"]) for s in metric_selectors(expression(rule))))

    def test_a_rule_reading_only_one_of_the_two_series_is_not_the_near_limit_rule(self) -> None:
        """SPECIFIED -- working set compared with the limit, not either
        alone."""
        path = self.rules_fixture(expr='container_memory_working_set_bytes{name!=""} > 1e9')
        self.assertEqual([], near_limit_rules(path))

    def test_a_rule_firing_only_at_the_limit_is_caught(self) -> None:
        """SPECIFIED -- "before the limit is reached"."""
        expr = RULE_EXPR.replace("> 0.9", ">= 1")
        rule = near_limit_rules(self.rules_fixture(expr=expr))[0]
        self.assertEqual([], fraction_thresholds(rule))

    def test_an_immediate_or_anonymous_rule_is_caught(self) -> None:
        """SPECIFIED -- "for a sustained period" and "identifying that
        container by name"."""
        immediate = near_limit_rules(self.rules_fixture(rule_for="0m"))[0]
        self.assertTrue(duration_is_immediate(immediate))
        anonymous = near_limit_rules(self.rules_fixture(summary="A container is near its limit"))[0]
        self.assertNotIn("labels.name", annotations_text(anonymous))

    def test_matching_that_drops_the_name_is_caught(self) -> None:
        """DERIVED -- `on (id)` alone, and `ignoring (name)`."""
        for clause in ("on (id)", "ignoring (name)"):
            with self.subTest(clause=clause):
                rule = near_limit_rules(self.rules_fixture(expr=RULE_EXPR.replace("on (id, name)", clause)))[0]
                self.assertTrue(matching_drops_the_name(rule))

    def test_an_unrestricted_series_is_caught(self) -> None:
        """SPECIFIED -- the requirement's restriction, on either series."""
        for target in ('container_memory_working_set_bytes{name!=""}', 'container_spec_memory_limit_bytes{name!=""}'):
            with self.subTest(target=target):
                bare = target.replace('{name!=""}', "")
                rule = near_limit_rules(self.rules_fixture(expr=RULE_EXPR.replace(target, bare)))[0]
                self.assertFalse(
                    all(restricts_to_a_named_container(s["matchers"]) for s in metric_selectors(expression(rule)))
                )

    def test_an_unfiltered_or_misplaced_zero_filter_is_caught(self) -> None:
        """DERIVED -- the discriminating half of "A container with no memory
        limit raises no near-limit alert": no filter at all, and a `> 0` that
        binds to the quotient rather than to the limit."""
        cases = {
            "no filter": 'container_memory_working_set_bytes{name!=""} / on (id, name) container_spec_memory_limit_bytes{name!=""} > 0.9',
            "misplaced": 'container_memory_working_set_bytes{name!=""} / on (id, name) container_spec_memory_limit_bytes{name!=""} > 0 > 0.9',
        }
        for case, expr in cases.items():
            with self.subTest(case=case):
                rule = near_limit_rules(self.rules_fixture(expr=expr))[0]
                self.assertEqual(1, unfiltered_limit_selectors(rule))

    def test_the_compose_escaping_is_undone_before_the_rules_are_read(self) -> None:
        """DERIVED -- the `$$` doubling Compose requires is undone, so the
        annotation read is the template Prometheus renders."""
        content = rules_content(self.rules_fixture())
        self.assertNotIn("$$", content)
        self.assertIn("$labels.name", content)

    def test_a_stack_with_no_rules_fails_rather_than_reading_nothing(self) -> None:
        """DERIVED -- non-vacuity: a missing rules config raises."""
        with self.assertRaises(AssertionError):
            near_limit_rules(self.write({"alpha": service_block()}))

    # -- the dashboard -------------------------------------------------------

    def dashboard_fixture(self, **kwargs: object) -> Path:
        return self.write({"grafana": service_block()}, {"any_dashboard_name": dashboard_config(**kwargs)})

    def test_the_panel_design_md_gives_is_accepted(self) -> None:
        """DERIVED -- the converse, including a panel nested in a row."""
        self.assertEqual([], memory_panel_offences(self.dashboard_fixture()))

    def test_a_panel_missing_a_series_or_a_legend_is_caught(self) -> None:
        """DERIVED -- each of design.md's three series removed or
        mislabelled, and the limit series left unfiltered."""
        usage = {"expr": 'sum by (name) (container_memory_usage_bytes{name!=""})', "legendFormat": "{{name}} usage"}
        working = {"expr": 'sum by (name) (container_memory_working_set_bytes{name!=""})', "legendFormat": "{{name}} working set"}
        limit = {"expr": 'container_spec_memory_limit_bytes{name!=""} > 0', "legendFormat": "{{name}} limit"}
        cases = {
            "no working set": [usage, limit],
            "no limit": [usage, working],
            "unfiltered limit": [usage, working, dict(limit, expr='container_spec_memory_limit_bytes{name!=""}')],
            "unlegended usage": [dict(usage, legendFormat=""), working, limit],
        }
        for case, targets in cases.items():
            with self.subTest(case=case):
                self.assertEqual(1, len(memory_panel_offences(self.dashboard_fixture(targets=targets))), case)

    def test_a_missing_dashboard_fails_rather_than_reading_nothing(self) -> None:
        """DERIVED -- non-vacuity: a dashboard of another title is not read
        as this one."""
        with self.assertRaises(AssertionError):
            memory_panel_offences(self.dashboard_fixture(title="Host health"))

    # -- the file itself -----------------------------------------------------

    def test_the_committed_file_is_the_one_these_assertions_read(self) -> None:
        """DERIVED -- ties every class above to the file the platform deploy
        workflow deploys."""
        self.assertEqual(ROOT / "platform" / "docker-compose.yml", PLATFORM_COMPOSE)
        self.assertTrue(PLATFORM_COMPOSE.is_file())

    def test_a_stack_with_no_services_fails_rather_than_reading_nothing(self) -> None:
        """DERIVED -- non-vacuity."""
        path = self.write({})
        with self.assertRaises(AssertionError):
            memory_limit_offences(path)


if __name__ == "__main__":
    unittest.main()
