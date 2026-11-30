"""Static and step-executing assertions that a rotated platform secret reaches
the running service.

Derived from the delta specifications of the OpenSpec change
`make-a-rotated-secret-reach-the-running-service`, before any implementation of
that change existed -- from those deltas at commit `8824298`, the commit holding
the approved plan. Per this repository's citation convention the change's own
path is not written here; see that change's `test-plan.md` for the
scenario-to-test mapping, the baseline, the scenarios deliberately left
uncovered and the obsolete-test search.

The deltas modify two requirements:

- `openspec/specs/iac-platform-deploy-pipeline/spec.md`, *A Shipped
  Configuration Change Is Visible to the Container Runtime* -- a value
  interpolated into embedded configuration is covered by a deploy-time property.
- `openspec/specs/iac-platform-services/spec.md`, *Metrics Dashboards Are
  Available* -- the credential the dashboard accepts is the one most recently
  delivered.

Every assertion is annotated SPECIFIED (it traces to SHALL text or a scenario in
a delta) or DERIVED (it traces to that change's `design.md` or `tasks.md`).

Arrangement
-----------
This project has no shared test arrangement, and this file imports from no
other test module: every reader below -- the repository root, the YAML loader,
the Compose interpolation detector, the render-step locator -- is declared here.
Each is listed under *Missing shared arrangement* in that change's
`test-plan.md`.

What this file runs
-------------------
The digest checks EXECUTE the workflow's render step: its `run:` body is handed
to `bash` in a temporary directory with dummy values for every name the step,
its job and the workflow declare, and the `platform/.env` it writes is read
back. That is what lets "computed from exactly those values, in Decision 2's
form" be asserted as a value rather than as a spelling. `bash` is the only
spawned command; nothing here needs a network, a credential, a container
runtime or a Terraform binary.

What no assertion here establishes
----------------------------------
That Compose actually replaces a container whose label moved, that Alertmanager
then uses the new value, or that Grafana accepts the new password and rejects
the old one. Those are properties of a running container; they are confirmed by
that change's tasks 2.4, 3.2 and 7.1-7.2, not by this file.

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # one test:
    python3 -m unittest discover --start-directory .github/tests \\
        -k test_every_service_interpolating_a_value_carries_the_digest_label

Run from the repository root.
"""

from __future__ import annotations

import copy
import hashlib
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Locations (declared locally: no shared arrangement)
# --------------------------------------------------------------------------


def _repo_root() -> Path:
    override = os.environ.get("REPO_ROOT")
    if override:
        return Path(override).resolve()
    here = Path(__file__).resolve()
    for candidate in (here, *here.parents):
        if (candidate / "openspec" / "config.yaml").is_file():
            return candidate
    raise RuntimeError("could not locate the repository root (no openspec/config.yaml)")


ROOT = _repo_root()
PLATFORM_COMPOSE = ROOT / "platform" / "docker-compose.yml"
PLATFORM_DEPLOY = ROOT / ".github" / "workflows" / "platform-deploy.yml"
ENV_FILE = "platform/.env"

# DERIVED -- design.md Decision 1 and tasks.md section 1 fix the label's key.
SECRET_DIGEST_LABEL = "platform.secret-digest"

# DERIVED -- design.md Decision 2: SHA-256, hex, first 12 characters.
DIGEST_LENGTH = 12

# Not used by any check: every check discovers qualifying services from the
# file. Recorded so `test_discovery_agrees_with_what_the_design_says_qualifies_today`
# can show that discovery is not vacuous. DERIVED -- design.md Context: "Today
# exactly one embedded configuration interpolates anything: alertmanager_config".
SERVICES_INTERPOLATING_TODAY = ("alertmanager",)

# DERIVED -- design.md Decision 3.
DASHBOARD_SERVICE = "grafana"
PASSWORD_VARIABLE = "GF_SECURITY_ADMIN_PASSWORD"


def load_yaml(path: Path) -> dict:
    if not path.is_file():
        raise AssertionError(f"{path} does not exist")
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise AssertionError(f"{path} does not parse as a mapping")
    return document


# --------------------------------------------------------------------------
# Compose interpolation, as Compose reads it
# --------------------------------------------------------------------------

NAME = re.compile(r"[_A-Za-z][_A-Za-z0-9]*")


def interpolated_names(text: str) -> set:
    """Every variable Compose would substitute into `text`.

    `$$` is a literal dollar and substitutes nothing; `${NAME}` with or without a
    `:-`, `-`, `:?`, `?`, `:+` or `+` suffix, and bare `$NAME`, both do. Scanning
    continues after a name, so a nested `${A:-${B}}` yields both.
    """
    names = set()
    index = 0
    while index < len(text):
        if text[index] != "$":
            index += 1
            continue
        following = text[index + 1 : index + 2]
        if following == "$":
            index += 2
            continue
        start = index + 2 if following == "{" else index + 1
        match = NAME.match(text, start)
        if match:
            names.add(match.group())
            index = match.end()
        else:
            index = start
    return names


def services_of(document: dict) -> dict:
    services = document.get("services")
    if not isinstance(services, dict) or not services:
        raise AssertionError("the stack definition declares no `services:` mapping")
    return services


def mounted_config_names(service: dict) -> list:
    entries = service.get("configs") if isinstance(service, dict) else None
    names = []
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and entry.get("source") is not None:
            names.append(str(entry["source"]))
        elif isinstance(entry, str) and entry.strip():
            names.append(entry)
    return names


def config_content(document: dict, name: str) -> str:
    configs = document.get("configs") if isinstance(document.get("configs"), dict) else {}
    definition = configs.get(name)
    if not isinstance(definition, dict) or not isinstance(definition.get("content"), str):
        raise AssertionError(
            f"config {name!r} is mounted but carries no inline `content:`, so what it "
            "interpolates cannot be read from this repository"
        )
    return definition["content"]


def interpolated_by_service(document: dict) -> dict:
    """`{service: names its mounted configs interpolate}` for every service, the
    empty set included."""
    return {
        name: set().union(
            *(interpolated_names(config_content(document, config)) for config in mounted_config_names(definition))
        )
        for name, definition in sorted(services_of(document).items())
    }


def qualifying_services(document: dict) -> dict:
    return {name: names for name, names in interpolated_by_service(document).items() if names}


def service_labels(service: dict) -> dict:
    labels = service.get("labels") if isinstance(service, dict) else None
    if isinstance(labels, dict):
        return {str(key): "" if value is None else str(value) for key, value in labels.items()}
    if isinstance(labels, list):
        pairs = {}
        for entry in labels:
            if isinstance(entry, str):
                key, _, value = entry.partition("=")
                pairs[key.strip()] = value.strip()
        return pairs
    return {}


def label_offences(document: dict) -> list:
    """Why the digest label is not on exactly the services that need it, or is
    not a reference to one deploy-time variable carrying no value."""
    offences = []
    by_service = interpolated_by_service(document)
    every_interpolated = set().union(*by_service.values())
    services = services_of(document)
    for name, names in by_service.items():
        labels = service_labels(services[name])
        if names and SECRET_DIGEST_LABEL not in labels:
            offences.append(
                f"{name}: its mounted configs interpolate {sorted(names)} and it carries no "
                f"`{SECRET_DIGEST_LABEL}` label, so rotating one of them replaces nothing"
            )
            continue
        if not names and SECRET_DIGEST_LABEL in labels:
            offences.append(
                f"{name}: carries `{SECRET_DIGEST_LABEL}` and its configs interpolate nothing"
            )
            continue
        if not names:
            continue
        referenced = interpolated_names(labels[SECRET_DIGEST_LABEL])
        if len(referenced) != 1:
            offences.append(
                f"{name}: `{SECRET_DIGEST_LABEL}` interpolates {sorted(referenced)}, not exactly "
                "one deploy-time variable"
            )
        elif referenced & every_interpolated:
            offences.append(
                f"{name}: `{SECRET_DIGEST_LABEL}` interpolates {sorted(referenced)}, a value an "
                "embedded configuration interpolates -- the label would carry the secret itself"
            )
    return offences


def digest_variable(document: dict, service: str) -> str:
    """The `.env` variable the service's label interpolates; where the label is
    absent or unreadable, the name design.md Decision 1 gives it, so the workflow
    checks stay attributable on their own."""
    labels = service_labels(services_of(document)[service])
    referenced = interpolated_names(labels.get(SECRET_DIGEST_LABEL, ""))
    if len(referenced) == 1:
        return next(iter(referenced))
    return f"{service.upper().replace('-', '_')}_SECRET_DIGEST"


def expected_digest(names, values: dict) -> str:
    """design.md Decision 2: for each name in sorted order, `name=value\\n`;
    SHA-256, hex, first twelve characters."""
    data = "".join(f"{name}={values[name]}\n" for name in sorted(names))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:DIGEST_LENGTH]


# --------------------------------------------------------------------------
# The render step, read
# --------------------------------------------------------------------------

ENV_FILE_REDIRECT = re.compile(
    r"(?:>>?|(?<![\w-])tee(?![\w-])(?:\s+-[\w-]+)*)\s*"
    r"""(?P<quote>["']?)(?:\./)?""" + re.escape(ENV_FILE) + r"(?P=quote)(?![\w.])"
)
FUNCTION_DEFINITION = re.compile(
    r"^\s*(?:function\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_-]*)\s*(?:\(\s*\))?\s*\{\s*$"
)
CALL = re.compile(r"^\s*(?P<name>[A-Za-z_][A-Za-z0-9_-]*)\s+(?P<rest>\S.*)$")
WORD = re.compile(r"""'([^']*)'|"([^"]*)"|(\S+)""")
EMITTING = re.compile(r"(?<![\w-])(?:echo|printf|cat|tee)(?![\w-])")
RUN_SCOPED_FILES = re.compile(r"\$\{?GITHUB_(?:OUTPUT|ENV|STEP_SUMMARY|PATH)\b")
XTRACE = re.compile(r"(?<![\w-])set\s+(?:-[A-Za-z]*x[A-Za-z]*|-o\s+xtrace)\b")
EXPRESSION = re.compile(r"\$\{\{.*?\}\}")


def expands(text: str, name: str) -> bool:
    return bool(re.search(r"\$\{?" + re.escape(name) + r"(?![A-Za-z0-9_])", text))


def steps_of(workflow: dict):
    for job_name, job in (workflow.get("jobs") or {}).items():
        for index, step in enumerate((job or {}).get("steps") or []):
            yield job_name, job, index, step


def render_step(workflow: dict) -> tuple:
    """`(job, step)` for the one step that writes the rendered `.env`, located by
    what it does rather than by its name."""
    found = [
        (job, step) for _, job, _, step in steps_of(workflow) if ENV_FILE_REDIRECT.search(str(step.get("run") or ""))
    ]
    if len(found) != 1:
        raise AssertionError(f"expected exactly one step writing {ENV_FILE}, found {len(found)}")
    return found[0]


def code_lines(body: str) -> list:
    return [
        (number, raw)
        for number, raw in enumerate(body.splitlines(), start=1)
        if raw.strip() and not raw.strip().startswith("#")
    ]


def function_spans(body: str) -> dict:
    """`{name: (first, last)}` line numbers of every shell function defined."""
    lines = body.splitlines()
    spans = {}
    for index, raw in enumerate(lines):
        match = FUNCTION_DEFINITION.match(raw)
        if not match:
            continue
        for offset in range(index + 1, len(lines)):
            if lines[offset].strip() == "}":
                spans[match.group("name")] = (index + 1, offset + 1)
                break
    return spans


def env_file_block(body: str) -> list:
    """`(number, text)` for the lines whose output becomes the rendered file."""
    lines = body.splitlines()
    for index, raw in enumerate(lines):
        match = ENV_FILE_REDIRECT.search(raw)
        if not match:
            continue
        before = raw[: match.start()].strip()
        if before and before != "}":
            return [(index + 1, before)]
        for offset in range(index - 1, -1, -1):
            if lines[offset].strip() == "{":
                return [
                    (number, lines[number - 1])
                    for number in range(offset + 2, index + 1)
                    if lines[number - 1].strip() and not lines[number - 1].strip().startswith("#")
                ]
        return []
    return []


def escaping_point(body: str, block: list):
    """The shell function the block calls most -- the single escaping point the
    rendered file is written through -- or `None`."""
    defined = function_spans(body)
    counts: dict = {}
    for _, text in block:
        match = CALL.match(text)
        if match and match.group("name") in defined:
            counts[match.group("name")] = counts.get(match.group("name"), 0) + 1
    return max(counts, key=counts.get) if counts else None


def call_arguments(rest: str) -> list:
    return [next(group for group in word.groups() if group is not None) for word in WORD.finditer(rest)]


def digest_sources(body: str, variable: str) -> set:
    """The shell variables whose value the block passes for `variable`."""
    sources = {variable}
    for _, text in env_file_block(body):
        match = CALL.match(text)
        if not match:
            continue
        arguments = call_arguments(match.group("rest"))
        if arguments and arguments[0] == variable:
            for argument in arguments[1:]:
                sources |= set(re.findall(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)", argument))
    return sources


def route_offences(workflow: dict, document: dict) -> list:
    """Why a digest variable does not reach `.env` through the escaping point
    alone."""
    _, step = render_step(workflow)
    body = str(step.get("run") or "")
    block = env_file_block(body)
    helper = escaping_point(body, block)
    offences = []
    if helper is None:
        return ["the block written into platform/.env calls no shell function defined in the step"]
    for service in sorted(qualifying_services(document)):
        variable = digest_variable(document, service)
        calls = [
            text
            for _, text in block
            if (match := CALL.match(text))
            and match.group("name") == helper
            and call_arguments(match.group("rest"))[:1] == [variable]
        ]
        if len(calls) != 1:
            offences.append(
                f"{service}: `{variable}` is passed through `{helper}` {len(calls)} times in the "
                "block written into platform/.env, not once"
            )
        for number, text in code_lines(body):
            match = ENV_FILE_REDIRECT.search(text)
            if match and text[: match.start()].strip() not in ("", "}") and variable in text:
                offences.append(
                    f"{service}: line {number} writes `{variable}` into platform/.env other than "
                    f"through `{helper}`: {text.strip()!r}"
                )
    return offences


def printing_offences(workflow: dict, document: dict) -> list:
    """Every workflow line that would put a digest where a reader can see it."""
    _, step = render_step(workflow)
    render_body = str(step.get("run") or "")
    block = env_file_block(render_body)
    helper = escaping_point(render_body, block)
    span = function_spans(render_body).get(helper or "", (0, -1))
    watched = set()
    for service in qualifying_services(document):
        watched |= digest_sources(render_body, digest_variable(document, service))
    offences = []
    for _, _, index, candidate in steps_of(workflow):
        body = str(candidate.get("run") or "")
        for number, text in code_lines(body):
            if candidate is step and span[0] <= number <= span[1]:
                continue
            if not (EMITTING.search(text) or RUN_SCOPED_FILES.search(text)):
                continue
            for name in sorted(watched):
                if expands(text, name):
                    offences.append(f"step {index} line {number} prints `${name}`: {text.strip()!r}")
    if XTRACE.search(render_body):
        offences.append("the render step turns on xtrace, which prints every expansion, the digest's included")
    return offences


# --------------------------------------------------------------------------
# The render step, executed
# --------------------------------------------------------------------------

GITHUB_FILES = ("GITHUB_OUTPUT", "GITHUB_ENV", "GITHUB_STEP_SUMMARY", "GITHUB_PATH")


class RenderRun:
    def __init__(self, env_text: str, output: str) -> None:
        self.env_text = env_text
        self.output = output

    def values_of(self, name: str) -> list:
        found = []
        for line in self.env_text.splitlines():
            if line.startswith(f"{name}="):
                value = line.split("=", 1)[1]
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                found.append(value)
        return found


def supplied_names(workflow: dict, document: dict) -> list:
    """Every name the render step may read: its own `env:`, its job's, the
    workflow's, and every name a mounted config interpolates."""
    job, step = render_step(workflow)
    names = set()
    for scope in (workflow, job, step):
        names |= {str(name) for name in (scope.get("env") or {})}
    names |= set().union(*interpolated_by_service(document).values())
    return sorted(names)


def dummy_values(names, salt: str = "") -> dict:
    """A value per name. Interpolated-looking values carry `$`, `"`, `\\`, `'`, `#`
    and a space, so a digest taken over the escaped form rather than the value as
    read would differ. A name ending in ADDRESS gets an address, in case the step
    validates one."""
    values = {}
    for position, name in enumerate(sorted(names)):
        if name.upper().endswith("ADDRESS"):
            values[name] = f"100.64.{position}.{1 if not salt else 2}"
        else:
            values[name] = f"https://example.invalid/{name}/{salt}x$y\"z\\w'q #t"
    return values


def run_render_step(workflow: dict, values: dict) -> RenderRun:
    _, step = render_step(workflow)
    shell = step.get("shell")
    if shell not in (None, "bash"):
        raise AssertionError(f"the render step runs under `{shell}`, which this harness does not emulate")
    body = EXPRESSION.sub("EXPR", str(step.get("run") or ""))
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        (root / "platform").mkdir()
        files = {name: root / name.lower() for name in GITHUB_FILES}
        for path in files.values():
            path.touch()
        environment = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": scratch,
            "LANG": "C.UTF-8",
            "GITHUB_WORKSPACE": scratch,
            **{name: str(path) for name, path in files.items()},
            **values,
        }
        result = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", body],
            cwd=scratch,
            env=environment,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise AssertionError(
                f"the render step exited {result.returncode} under dummy values; "
                f"stderr: {result.stderr[-800:]!r}"
            )
        rendered = root / ENV_FILE
        if not rendered.is_file():
            raise AssertionError(f"the render step ran and wrote no {ENV_FILE}")
        output = result.stdout + result.stderr + "".join(p.read_text() for p in files.values())
        return RenderRun(rendered.read_text(encoding="utf-8"), output)


def digest_form_offences(workflow: dict, document: dict) -> list:
    """Why a rendered digest is not Decision 2's digest of exactly the values its
    service's configs interpolate, or is printed by the run."""
    qualifying = qualifying_services(document)
    if not qualifying:
        return ["no service's mounted configs interpolate anything, so there is no digest to check"]
    values = dummy_values(supplied_names(workflow, document))
    run = run_render_step(workflow, values)
    offences = []
    for service, names in sorted(qualifying.items()):
        variable = digest_variable(document, service)
        rendered = run.values_of(variable)
        if len(rendered) != 1:
            offences.append(f"{service}: `{variable}` appears {len(rendered)} times in the rendered .env, not once")
            continue
        expected = expected_digest(names, values)
        if rendered[0] != expected:
            offences.append(
                f"{service}: `{variable}` rendered {rendered[0]!r}; Decision 2's digest of "
                f"{sorted(names)} over the same values is {expected!r}"
            )
        if rendered[0] and rendered[0] in run.output:
            offences.append(f"{service}: the render step's output carries `{variable}`'s value")
    return offences


def digest_movement_offences(workflow: dict, document: dict) -> list:
    """Why a digest does not move exactly when its own values move."""
    qualifying = qualifying_services(document)
    if not qualifying:
        return ["no service's mounted configs interpolate anything, so there is no digest to check"]
    names = supplied_names(workflow, document)
    base_values = dummy_values(names)
    base = run_render_step(workflow, base_values)
    again = run_render_step(workflow, dict(base_values))
    offences = []
    for service, own in sorted(qualifying.items()):
        variable = digest_variable(document, service)
        first = base.values_of(variable)
        if len(first) != 1:
            offences.append(f"{service}: `{variable}` is not rendered once, so nothing about its movement is readable")
            continue
        if again.values_of(variable) != first:
            offences.append(f"{service}: the same values rendered twice give different `{variable}`")
        for name in sorted(own):
            rotated = dict(base_values, **{name: base_values[name] + "-rotated"})
            if run_render_step(workflow, rotated).values_of(variable) == first:
                offences.append(f"{service}: rotating `{name}` leaves `{variable}` unchanged")
        others = [name for name in names if name not in own]
        if others:
            changed = dict(base_values, **{k: v for k, v in dummy_values(others, salt="other").items()})
            if run_render_step(workflow, changed).values_of(variable) != first:
                offences.append(
                    f"{service}: changing only values its configs do not interpolate moves `{variable}`"
                )
    return offences


# --------------------------------------------------------------------------
# The dashboard's start-up wrapper
# --------------------------------------------------------------------------

RESET_PIPELINE = re.compile(
    r"(?P<feed>(?<![\w-])(?:printf|echo)\b[^|;&\n]*)\|\s*"
    r"(?P<reset>grafana(?:\s+cli|-cli)\b[^|;&\n]*\breset-admin-password\b[^|;&\n]*)"
)
SERVER_ON_SUCCESS = re.compile(r"\s*&&\s*(?:exec\s+)?/run\.sh\b")
SEGMENT_SPLIT = re.compile(r"\|\||&&|[|;\n]")


def as_text(value) -> str:
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return "" if value is None else str(value)


def environment_names(service: dict) -> set:
    environment = service.get("environment")
    if isinstance(environment, dict):
        return {str(key) for key in environment}
    if isinstance(environment, list):
        return {str(entry).split("=", 1)[0] for entry in environment}
    return set()


def wrapper_offences(service: dict) -> list:
    """Why the dashboard service does not, on every start, set its admin password
    from its own environment over stdin and start the server only on success."""
    entrypoint = as_text(service.get("entrypoint"))
    whole = entrypoint + " " + as_text(service.get("command"))
    if not entrypoint.strip():
        return [
            "the dashboard service overrides no entrypoint, so on start only the image's own "
            "runs and nothing sets the admin password from the delivered value"
        ]
    offences = []
    leaked = interpolated_names(whole)
    if leaked:
        offences.append(
            f"Compose would substitute {sorted(leaked)} into the entrypoint or command, so a "
            "deploy-time value would sit in the service definition"
        )
    if not re.search(r"\$\$\{?" + PASSWORD_VARIABLE + r"(?![A-Za-z0-9_])", entrypoint):
        offences.append(f"the entrypoint does not reference the container's `$${PASSWORD_VARIABLE}`")
    if PASSWORD_VARIABLE not in environment_names(service):
        offences.append(f"the service's `environment:` does not define `{PASSWORD_VARIABLE}`")
    script = entrypoint.replace("$$", "$")
    for segment in SEGMENT_SPLIT.split(script):
        if "reset-admin-password" in segment and expands(segment, PASSWORD_VARIABLE):
            offences.append(f"the password is passed as an argument: {segment.strip()!r}")
    match = RESET_PIPELINE.search(script)
    if not match or not expands(match.group("feed"), PASSWORD_VARIABLE) or "--password-from-stdin" not in match.group("reset"):
        offences.append(
            f"no pipeline feeds `${PASSWORD_VARIABLE}` from a builtin over stdin into "
            "`grafana cli ... admin reset-admin-password --password-from-stdin`"
        )
    elif not SERVER_ON_SUCCESS.match(script, match.end()):
        offences.append("the server (`/run.sh`) is not started with `&&` directly after the reset")
    return offences


# --------------------------------------------------------------------------
# Fixtures for the discriminators
# --------------------------------------------------------------------------

CONFORMING_WRAPPER = (
    "printf '%s' \"$$GF_SECURITY_ADMIN_PASSWORD\" | grafana cli --homepath /usr/share/grafana "
    "admin reset-admin-password --password-from-stdin && exec /run.sh"
)

CONFORMING_DOCUMENT = {
    "services": {
        "alertmanager": {
            "image": "prom/alertmanager:v0",
            "labels": {
                "platform.config-checksum": "000000000000",
                SECRET_DIGEST_LABEL: "${ALERTMANAGER_SECRET_DIGEST}",
            },
            "configs": [{"source": "alertmanager_config", "target": "/etc/alertmanager/alertmanager.yml"}],
        },
        "prometheus": {
            "image": "prom/prometheus:v0",
            "labels": {"platform.config-checksum": "111111111111"},
            "configs": [{"source": "prometheus_config"}, {"source": "prometheus_rules"}],
        },
        "postgres": {"image": "postgres:16"},
        "grafana": {
            "image": "grafana/grafana:13.3.0",
            "entrypoint": ["/bin/sh", "-c", CONFORMING_WRAPPER],
            "environment": {PASSWORD_VARIABLE: "${GRAFANA_ADMIN_PASSWORD}"},
        },
    },
    "configs": {
        "alertmanager_config": {
            "content": "receivers:\n  - api_url: ${SLACK_WEBHOOK_URL}\n  - url: ${DEADMANSWITCH_URL}\n"
        },
        "prometheus_config": {"content": "scrape_configs: []\n"},
        "prometheus_rules": {"content": "summary: '{{ $$labels.instance }} is down'\n"},
    },
}

CONFORMING_BODY = r"""set -euo pipefail
umask 077
render() {
  local name="$1"
  local value="$2"
  local escaped="$value"
  escaped="${escaped//\\/\\\\}"
  escaped="${escaped//\"/\\\"}"
  escaped="${escaped//\$/\$\$}"
  printf '%s="%s"\n' "$name" "$escaped"
}
read -r digest _ < <(sha256sum <<<"DEADMANSWITCH_URL=${DEADMANSWITCH_URL}"$'\n'"SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}")
{
  render ACME_EMAIL "$ACME_EMAIL"
  render DEADMANSWITCH_URL "$DEADMANSWITCH_URL"
  render SLACK_WEBHOOK_URL "$SLACK_WEBHOOK_URL"
  render ALERTMANAGER_SECRET_DIGEST "${digest:0:12}"
} >platform/.env
"""


def fixture_document() -> dict:
    return copy.deepcopy(CONFORMING_DOCUMENT)


def fixture_workflow(body: str = CONFORMING_BODY) -> dict:
    return {
        "jobs": {
            "deploy": {
                "steps": [
                    {
                        "name": "Render .env from secrets",
                        "env": {
                            "ACME_EMAIL": "${{ secrets.PLATFORM_ACME_EMAIL }}",
                            "DEADMANSWITCH_URL": "${{ secrets.PLATFORM_DEADMANSWITCH_URL }}",
                            "SLACK_WEBHOOK_URL": "${{ secrets.PLATFORM_SLACK_WEBHOOK_URL }}",
                        },
                        "run": body,
                    }
                ]
            }
        }
    }


# --------------------------------------------------------------------------
# iac-platform-deploy-pipeline: the committed files
# --------------------------------------------------------------------------


class TestEveryInterpolatedValueIsCoveredByTheDigestLabel(unittest.TestCase):
    """MODIFIED requirement: A Shipped Configuration Change Is Visible to the
    Container Runtime -- scenario "Every interpolated value is covered" (the
    stack-definition half); task 1.1."""

    def setUp(self) -> None:
        self.document = load_yaml(PLATFORM_COMPOSE)

    def test_every_service_interpolating_a_value_carries_the_digest_label(self) -> None:
        """SPECIFIED -- "every service whose mounted embedded configuration
        interpolates a value SHALL carry the deploy-time property" and "no
        service whose configuration interpolates nothing SHALL carry it". The
        label's key is DERIVED (Decision 1)."""
        self.assertEqual([], label_offences(self.document))

    def test_discovery_agrees_with_what_the_design_says_qualifies_today(self) -> None:
        """DERIVED -- design.md Context. Keeps the discovery above from passing
        having found nothing, and holds that `prometheus_rules`' `$$labels` does
        not make `prometheus` qualify."""
        self.assertEqual(sorted(SERVICES_INTERPOLATING_TODAY), sorted(qualifying_services(self.document)))

    def test_the_digest_variable_is_named_as_decision_one_names_it(self) -> None:
        """DERIVED -- design.md Decision 1: `<SERVICE>_SECRET_DIGEST`."""
        for service in qualifying_services(self.document):
            labels = service_labels(services_of(self.document)[service])
            referenced = interpolated_names(labels.get(SECRET_DIGEST_LABEL, ""))
            self.assertEqual(
                {f"{service.upper().replace('-', '_')}_SECRET_DIGEST"},
                referenced,
                f"{service}: `{SECRET_DIGEST_LABEL}` does not interpolate the variable Decision 1 names",
            )


class TestTheDeployComputesTheDigestFromExactlyThoseValues(unittest.TestCase):
    """MODIFIED requirement: A Shipped Configuration Change Is Visible to the
    Container Runtime -- scenarios "Every interpolated value is covered" (the
    workflow half), "A rotated value interpolated into embedded configuration
    reaches the running service", "A deploy rotating no interpolated value
    replaces nothing on that account" and "The deploy-time property discloses no
    value"; task 1.2. Executes the committed render step."""

    def setUp(self) -> None:
        self.workflow = load_yaml(PLATFORM_DEPLOY)
        self.document = load_yaml(PLATFORM_COMPOSE)

    def test_the_rendered_digest_is_decision_twos_digest_of_exactly_the_interpolated_values(self) -> None:
        """SPECIFIED -- "computed by the deploy job at deploy time from exactly the
        values that service's embedded configuration interpolates" and "computed
        by a one-way digest of the values". The form (SHA-256, sorted
        `name=value\\n`, twelve hex characters, the value as read rather than as
        escaped) is DERIVED from Decision 2."""
        self.assertEqual([], digest_form_offences(self.workflow, self.document))

    def test_the_digest_moves_exactly_when_its_own_values_move(self) -> None:
        """SPECIFIED -- "which changes whenever any of those values changes and
        does not change when none of them does, nor when a value only another
        service interpolates changes"."""
        self.assertEqual([], digest_movement_offences(self.workflow, self.document))

    def test_the_digest_is_written_through_the_escaping_point_and_nowhere_else(self) -> None:
        """SPECIFIED -- "the property SHALL be written through the single
        escaping point *Platform Secrets Rendered from CI at Deploy Time*
        requires"."""
        self.assertEqual([], route_offences(self.workflow, self.document))


class TestNoLinePrintsTheDigest(unittest.TestCase):
    """MODIFIED requirement: A Shipped Configuration Change Is Visible to the
    Container Runtime -- "the deploy job SHALL NOT print it", and scenario "The
    deploy-time property discloses no value"; task 1.3. The executed half is in
    `digest_form_offences`, which also checks the run's output."""

    def test_no_line_of_the_workflow_prints_the_digest(self) -> None:
        """SPECIFIED. The xtrace clause is DERIVED: `set -x` prints every
        expansion without naming any."""
        self.assertEqual([], printing_offences(load_yaml(PLATFORM_DEPLOY), load_yaml(PLATFORM_COMPOSE)))


# --------------------------------------------------------------------------
# iac-platform-services: the committed file
# --------------------------------------------------------------------------


class TestTheDashboardSetsItsDeliveredCredentialOnEveryStart(unittest.TestCase):
    """MODIFIED requirement: Metrics Dashboards Are Available -- "The credential
    the dashboard interface accepts SHALL be the one the most recent deploy
    delivered ... Where the credential ... cannot be made the accepted one, the
    interface SHALL NOT become ready ... SHALL NOT place it in any process's
    arguments or in the service definition"; task 1.4. Only the definition's
    shape is read here; that Grafana honours it is a running container's
    property, confirmed by tasks 3.2 and 7.1."""

    def test_the_dashboard_entrypoint_sets_the_password_over_stdin_before_the_server(self) -> None:
        """SPECIFIED as to every start, own environment, stdin rather than an
        argument, server only on success, and nothing in the definition. DERIVED
        (Decision 3) as to `grafana cli ... reset-admin-password
        --password-from-stdin`, `&&`, `/run.sh` and `$$GF_SECURITY_ADMIN_PASSWORD`."""
        services = services_of(load_yaml(PLATFORM_COMPOSE))
        self.assertIn(DASHBOARD_SERVICE, services)
        self.assertEqual([], wrapper_offences(services[DASHBOARD_SERVICE]))


# --------------------------------------------------------------------------
# The reads above discriminate (fixture-driven; green from the moment written)
# --------------------------------------------------------------------------


class TestTheseReadsDiscriminate(unittest.TestCase):
    """Every predicate above, run over material this file supplies: once over a
    conforming shape, which shows the predicates are satisfiable together, and
    once per defect tasks.md section 1 names. Expected to pass from the moment
    it is written, which is not coverage of the change."""

    # -- the detector --

    def test_the_detector_reads_compose_interpolation(self) -> None:
        self.assertEqual({"A", "B"}, interpolated_names("${A:-${B}}"))
        self.assertEqual({"X"}, interpolated_names("$$$X"))
        self.assertEqual({"A"}, interpolated_names("${A:?missing} $$labels {{ $$value }}"))
        self.assertEqual(set(), interpolated_names("$$labels.instance $$1 $ 5"))

    # -- task 1.1 --

    def test_the_conforming_stack_reports_no_label_offence(self) -> None:
        self.assertEqual([], label_offences(fixture_document()))
        self.assertEqual(["alertmanager"], sorted(qualifying_services(fixture_document())))

    def test_a_config_gaining_a_braced_reference_without_the_label_is_caught(self) -> None:
        document = fixture_document()
        document["configs"]["prometheus_config"]["content"] += "remote: ${REMOTE_URL}\n"
        self.assertTrue(any(o.startswith("prometheus:") for o in label_offences(document)))

    def test_a_config_gaining_a_bare_reference_without_the_label_is_caught(self) -> None:
        document = fixture_document()
        document["configs"]["prometheus_config"]["content"] += "remote: $REMOTE_URL\n"
        self.assertTrue(any(o.startswith("prometheus:") for o in label_offences(document)))

    def test_the_label_on_a_service_interpolating_nothing_is_caught(self) -> None:
        document = fixture_document()
        document["services"]["postgres"]["labels"] = {SECRET_DIGEST_LABEL: "${POSTGRES_SECRET_DIGEST}"}
        self.assertTrue(any(o.startswith("postgres:") for o in label_offences(document)))

    def test_a_label_carrying_the_secret_itself_is_caught(self) -> None:
        document = fixture_document()
        document["services"]["alertmanager"]["labels"][SECRET_DIGEST_LABEL] = "${SLACK_WEBHOOK_URL}"
        self.assertTrue(any("carry the secret" in o for o in label_offences(document)))

    def _committed_copy(self) -> dict:
        return load_yaml(PLATFORM_COMPOSE)

    def test_the_committed_stack_with_prometheus_interpolating_is_caught(self) -> None:
        """Task 1.1's falsification, on a copy of the committed file."""
        for reference in ("${REMOTE_URL}", "$REMOTE_URL"):
            with self.subTest(reference=reference):
                document = self._committed_copy()
                mounts = mounted_config_names(services_of(document)["prometheus"])
                self.assertTrue(mounts, "prometheus mounts no config in the committed stack")
                document["configs"][mounts[0]]["content"] += f"\nremote: {reference}\n"
                self.assertTrue(any(o.startswith("prometheus:") for o in label_offences(document)))

    def test_the_committed_stack_with_a_label_on_postgres_is_caught(self) -> None:
        document = self._committed_copy()
        self.assertIn("postgres", services_of(document))
        services_of(document)["postgres"]["labels"] = {SECRET_DIGEST_LABEL: "${POSTGRES_SECRET_DIGEST}"}
        self.assertTrue(any(o.startswith("postgres:") for o in label_offences(document)))

    # -- task 1.2 --

    def test_the_conforming_render_step_reports_no_digest_offence(self) -> None:
        self.assertEqual([], digest_form_offences(fixture_workflow(), fixture_document()))
        self.assertEqual([], digest_movement_offences(fixture_workflow(), fixture_document()))
        self.assertEqual([], route_offences(fixture_workflow(), fixture_document()))
        self.assertEqual([], printing_offences(fixture_workflow(), fixture_document()))

    def test_a_third_interpolated_name_the_step_does_not_digest_is_caught(self) -> None:
        document = fixture_document()
        document["configs"]["alertmanager_config"]["content"] += "  - key: ${PAGERDUTY_KEY}\n"
        offences = digest_form_offences(fixture_workflow(), document)
        self.assertTrue(any("Decision 2's digest" in o for o in offences), offences)
        offences = digest_movement_offences(fixture_workflow(), document)
        self.assertTrue(any("rotating `PAGERDUTY_KEY`" in o for o in offences), offences)

    def test_names_out_of_sorted_order_are_caught(self) -> None:
        """DERIVED -- Decision 2's sorted order."""
        body = CONFORMING_BODY.replace(
            '"DEADMANSWITCH_URL=${DEADMANSWITCH_URL}"$\'\\n\'"SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}"',
            '"SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}"$\'\\n\'"DEADMANSWITCH_URL=${DEADMANSWITCH_URL}"',
        )
        self.assertNotEqual(CONFORMING_BODY, body)
        offences = digest_form_offences(fixture_workflow(body), fixture_document())
        self.assertTrue(any("Decision 2's digest" in o for o in offences), offences)

    def test_a_digest_written_into_the_file_other_than_through_render_is_caught(self) -> None:
        body = CONFORMING_BODY.replace(
            '  render ALERTMANAGER_SECRET_DIGEST "${digest:0:12}"\n', ""
        ) + 'echo "ALERTMANAGER_SECRET_DIGEST=${digest:0:12}" >>platform/.env\n'
        offences = route_offences(fixture_workflow(body), fixture_document())
        self.assertTrue(any("other than through `render`" in o for o in offences), offences)
        self.assertTrue(any("0 times" in o for o in offences), offences)

    # -- task 1.3 --

    def test_a_step_that_echoes_the_digest_is_caught(self) -> None:
        body = CONFORMING_BODY + 'echo "::notice::alertmanager digest ${digest:0:12}"\n'
        offences = printing_offences(fixture_workflow(body), fixture_document())
        self.assertTrue(any("prints `$digest`" in o for o in offences), offences)
        offences = digest_form_offences(fixture_workflow(body), fixture_document())
        self.assertTrue(any("output carries" in o for o in offences), offences)

    def test_xtrace_in_the_render_step_is_caught(self) -> None:
        body = CONFORMING_BODY.replace("set -euo pipefail", "set -euxo pipefail")
        offences = printing_offences(fixture_workflow(body), fixture_document())
        self.assertTrue(any("xtrace" in o for o in offences), offences)

    # -- task 1.4 --

    def _grafana(self, wrapper: str) -> dict:
        service = fixture_document()["services"]["grafana"]
        service["entrypoint"] = ["/bin/sh", "-c", wrapper]
        return service

    def test_the_conforming_wrapper_reports_no_offence(self) -> None:
        self.assertEqual([], wrapper_offences(self._grafana(CONFORMING_WRAPPER)))

    def test_a_password_passed_as_an_argument_is_caught(self) -> None:
        wrapper = (
            "grafana cli --homepath /usr/share/grafana admin reset-admin-password "
            '"$$GF_SECURITY_ADMIN_PASSWORD" && exec /run.sh'
        )
        offences = wrapper_offences(self._grafana(wrapper))
        self.assertTrue(any("as an argument" in o for o in offences), offences)

    def test_a_server_started_regardless_of_the_reset_is_caught(self) -> None:
        offences = wrapper_offences(self._grafana(CONFORMING_WRAPPER.replace(" && ", " ; ")))
        self.assertTrue(any("`&&`" in o for o in offences), offences)

    def test_an_env_file_value_written_into_the_wrapper_is_caught(self) -> None:
        wrapper = CONFORMING_WRAPPER.replace("$$GF_SECURITY_ADMIN_PASSWORD", "${GRAFANA_ADMIN_PASSWORD}")
        offences = wrapper_offences(self._grafana(wrapper))
        self.assertTrue(any("GRAFANA_ADMIN_PASSWORD" in o and "substitute" in o for o in offences), offences)

    def test_a_single_dollar_reference_is_caught(self) -> None:
        """DERIVED -- Decision 3: one `$` is interpolated by Compose from `.env`."""
        wrapper = CONFORMING_WRAPPER.replace("$$GF_", "$GF_")
        offences = wrapper_offences(self._grafana(wrapper))
        self.assertTrue(any("substitute" in o for o in offences), offences)

    def test_no_entrypoint_at_all_is_caught(self) -> None:
        service = fixture_document()["services"]["grafana"]
        del service["entrypoint"]
        self.assertEqual(1, len(wrapper_offences(service)))


if __name__ == "__main__":
    unittest.main()
