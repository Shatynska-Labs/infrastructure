"""Static reads for the requirements that read narrower than they are.

Derived from the delta specs of the OpenSpec change
`rename-the-requirements-that-read-narrower-than-they-are`, before any of its
implementation existed. The change's own artifacts are cited here by the
change's name and the artifact's name, never by path: a change's directory moves
when it is archived. Its `test-plan.md` holds the scenario-to-test mapping, the
baseline, the classification of every assertion below, and the scenarios this
module deliberately leaves to other suites or to review.

What this module asserts
------------------------
1. No workflow reads, or waits on, a reviewer setting of its own -- the static
   half of *Each Stack's Apply Runs Its Own Saved Plan*
   (`openspec/specs/iac-cicd-pipeline/spec.md`), scenarios "The apply waits only
   on its own Environment's protection rules" and "Reinstating a reviewer needs
   no change to the workflow".
2. The committed texts the change's tasks.md names no longer state, as fact,
   that production's Environment requires a reviewer. DERIVED: no scenario
   names these files; the obligation is the proposal's last bullet and
   tasks.md 2.1 to 2.4 and 2.6, resting on that requirement's "No stack's
   Environment is required to require a reviewer".
3. The rebuild runbook cites the backup requirement by the name that replaces
   the one it cites today, and the production stack's pipeline declaration
   cites the apply requirement by its new name.
4. No file outside `openspec/` cites the retired scenario title "Merge does not
   apply immediately". DERIVED: the `REMOVED` block's reason, and tasks.md 3.2
   and 4.3.
5. Every stack exposes its own server toggle, and every stack declaring a volume
   its own volume toggle -- *Conditional Server Creation*
   (`openspec/specs/iac-server-lifecycle/spec.md`) and *Conditional Volume
   Creation* (`openspec/specs/iac-data-volumes/spec.md`), which widen the
   obligation from one stack to every stack.
6. The host-baseline playbook applies the tailnet and operator-account roles
   to every host it converges -- *Host Joins a Private Tailnet for Non-Operator
   SSH Access* and *Unprivileged Operator Accounts Support Interactive Host
   Inspection* (`openspec/specs/iac-host-configuration/spec.md`), widened from
   "the prod host".

Three of the requirement names above are added by this change, so until it is
archived they resolve to nothing under `openspec/specs/`. That is the interval
AGENTS.md accepts, and they are written in full rather than weakened.

What no assertion here establishes
----------------------------------
Whether any GitHub Environment requires a reviewer. That is a repository
setting, readable only by a network call this suite may not make. Item 2 reads
fixed phrases: a retired claim reintroduced in other words is invisible to it,
and is review's to catch. The four requirement names the change retires are
deliberately NOT named in this module: once the change is archived,
`test_the_retired_requirement_names_are_gone.py` forbids them in every
committed file outside `openspec/` but its own, this one included; see
test-plan.md for why no pre-archive copy of that sweep is written here.

Arrangement
-----------
This suite has no shared test arrangement (AGENTS.md, "Testing"). Every helper
below is declared here, including the tracked-file listing and the line
flattening that sibling modules also carry; a test module does not import
another test module's helpers. Each is listed under "Missing shared
arrangement" in test-plan.md.

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # or one class or test, by name, from the repository root:
    python3 -m unittest discover --start-directory .github/tests \\
        -k test_the_requirements_read_as_wide_as_they_are
"""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path
from typing import Mapping, Sequence

import yaml

ROOT = Path(__file__).resolve().parents[2]

THIS_MODULE = ".github/tests/test_the_requirements_read_as_wide_as_they_are.py"


# --------------------------------------------------------------------------
# The tracked tree
#
# Repository-scope reads list TRACKED files rather than walking the directory,
# so that a developer's provisioned content (`.molecule-home/`, sibling working
# trees) is never read as committed. Declared locally: the sibling helper lives
# in a test module, and this suite has no shared arrangement.
# --------------------------------------------------------------------------


class TrackedTreeUnavailable(AssertionError):
    """The tracked files could not be listed. An assertion error, never a skip:
    a read that skips reports success over a tree nothing examined."""


def tracked_names(root: Path = ROOT) -> list[str]:
    """Every tracked path, repository-relative, as `git ls-files` lists it."""
    try:
        listed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            timeout=120,
        )
    except (FileNotFoundError, subprocess.SubprocessError) as error:
        raise TrackedTreeUnavailable(
            f"the tracked files could not be listed: {error}"
        ) from None
    if listed.returncode != 0:
        raise TrackedTreeUnavailable(
            "`git ls-files` failed: " + listed.stderr.decode("utf-8", "replace").strip()
        )
    names = [name for name in listed.stdout.decode("utf-8").split("\0") if name]
    if not names:
        raise TrackedTreeUnavailable("`git ls-files` listed nothing")
    return names


def tracked_text(name: str, root: Path = ROOT) -> str:
    """One tracked file as text, undecodable bytes replaced rather than raised."""
    return (root / name).read_bytes().decode("utf-8", errors="replace")


# --------------------------------------------------------------------------
# Reading a phrase the way a file wraps it
#
# A phrase is found in a NORMALISED rendering: each line stripped of its
# indentation and one leading run of comment or list markers, lines joined by a
# single space, a blank line contributing a character no phrase contains (so
# nothing matches across a paragraph break), double quotes, backticks and
# asterisks removed (so a phrase split across Python string literals, or set in
# code or emphasis, still reads as one), whitespace collapsed, case folded.
# The phrase is normalised the same way, so the two always compare like for like.
# --------------------------------------------------------------------------

LEADING_MARKERS = re.compile(r'^\s*(?:[#*/\-"]+\s*)?')
BREAK = "\x00"
DROPPED = str.maketrans("", "", '"`*')


def normalised(text: str) -> str:
    pieces = []
    for line in text.splitlines():
        stripped = LEADING_MARKERS.sub("", line).strip()
        pieces.append(stripped if stripped else BREAK)
    joined = " ".join(pieces).translate(DROPPED)
    return re.sub(r"[ \t]+", " ", joined).casefold()


def states(text: str, phrase: str) -> bool:
    """Whether `text` states `phrase`, however the file wraps or marks it up."""
    return normalised(phrase).strip() in normalised(text)


def phrases_stated(text: str, phrases: Sequence[str]) -> list[str]:
    return [phrase for phrase in phrases if states(text, phrase)]


# --------------------------------------------------------------------------
# 1. iac-cicd-pipeline / Each Stack's Apply Runs Its Own Saved Plan
#
# "Whether that pauses for a human is a property of the GitHub Environment's
# protection rules ... and not of the workflow", and "The workflow SHALL be the
# same whichever setting an Environment has, so that reinstating a reviewer is a
# repository setting and requires no change here."
#
# The static half is that no workflow depends on a reviewer setting: none reads
# an Environment's protection rules, none conditions a step or job on a review,
# and none inserts an approval of its own. That an apply job attaches to its
# stack's Environment at all -- the other half -- is asserted already, and is
# not re-derived here (see test-plan.md).
# --------------------------------------------------------------------------

WORKFLOWS_PREFIX = ".github/workflows/"

REVIEWER_SETTING = re.compile(
    r"protection_rules|required_reviewers|deployment_protection|wait_timer"
    r"|repos/\S*/environments\b|/environment[s]/",
    re.IGNORECASE,
)
APPROVAL_ACTION = re.compile(r"^\s*(?:-\s*)?uses:\s*\S*approv", re.IGNORECASE)
REVIEW_CONDITION = re.compile(r"^\s*(?:-\s*)?if:.*review", re.IGNORECASE)


def _code_of(line: str) -> str:
    """A workflow line without its comment. A whole-line comment is dropped; a
    trailing one is cut at ` #`, which no expression this check reads contains."""
    if line.lstrip().startswith("#"):
        return ""
    return line.split(" #", 1)[0]


def reviewer_dependencies(path: str, text: str) -> list[str]:
    """Every line of a workflow that makes it depend on a reviewer setting."""
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        code = _code_of(line)
        if not code.strip():
            continue
        if REVIEWER_SETTING.search(code):
            found.append(f"{path}:{number}: reads an Environment's protection settings: {code.strip()}")
        elif APPROVAL_ACTION.search(code):
            found.append(f"{path}:{number}: inserts an approval step of its own: {code.strip()}")
        elif REVIEW_CONDITION.search(code):
            found.append(f"{path}:{number}: conditions on a review: {code.strip()}")
    return found


def workflow_files(names: Sequence[str]) -> list[str]:
    return sorted(
        name
        for name in names
        if name.startswith(WORKFLOWS_PREFIX) and name.endswith((".yml", ".yaml"))
    )


class TestNoWorkflowDependsOnAReviewerSetting(unittest.TestCase):
    """SPECIFIED -- *Each Stack's Apply Runs Its Own Saved Plan*
    (`openspec/specs/iac-cicd-pipeline/spec.md`), scenarios "The apply waits
    only on its own Environment's protection rules" ("immediately, where they
    require no reviewer") and "Reinstating a reviewer needs no change to the
    workflow" ("no file under `.github/workflows/` SHALL need to change for the
    apply job to wait for that reviewer, or to stop waiting").

    A workflow that read an Environment's reviewer setting, branched on a
    review, or added an approval step of its own is one that a settings change
    would have to be mirrored into, or one that waits on something other than
    the Environment's rules. What this cannot establish is that the pause
    happens: that is GitHub's, at run time.
    """

    def setUp(self) -> None:
        self.names = tracked_names()
        self.workflows = workflow_files(self.names)

    def test_the_workflows_are_read_at_all(self) -> None:
        """DERIVED -- an empty read satisfies the assertion below."""
        self.assertIn(".github/workflows/apply.yml", self.workflows)

    def test_no_workflow_depends_on_a_reviewer_setting(self) -> None:
        """SPECIFIED -- see the class docstring."""
        offences = [
            offence
            for name in self.workflows
            for offence in reviewer_dependencies(name, tracked_text(name))
        ]
        self.assertEqual(
            [],
            offences,
            "a workflow depends on whether an Environment requires a reviewer, so "
            "reinstating or removing one would need a workflow change, or a job waits "
            f"on something other than its Environment's protection rules: {offences}",
        )


# --------------------------------------------------------------------------
# 2. Committed texts stop stating that production requires a reviewer
#
# DERIVED. The phrases are the ones the change's tasks.md quotes as the text to
# replace, each scoped to the file tasks.md names for it. Statements conditional
# on an Environment requiring a reviewer are what the replacement text is
# expected to say, so no phrase here is a bare mention of a reviewer.
#
# Two quoted phrases are deliberately NOT asserted: README's "its apply requires
# no reviewer" and staging's `pipeline.yml` "requires NO reviewer". Both are
# still true; what tasks.md 2.1 and 2.3 change is that they are presented as
# what distinguishes staging, which no phrase match can read.
# --------------------------------------------------------------------------

AGENTS_FILE = "AGENTS.md"
README = "README.md"
RUNBOOK = "docs/runbook-rebuild.md"
PRODUCTION_DECLARATION = "terraform/stacks/main-production/pipeline.yml"
SUITE_PREFIX = ".github/tests/"

RETIRED_CLAIMS: Mapping[str, tuple[str, ...]] = {
    # tasks.md 2.2
    AGENTS_FILE: ("Prod's apply waits for a human to approve the saved plan",),
    # tasks.md 2.3
    README: (
        "gates every apply behind manual approval",
        "for `main-production` means a required reviewer",
        "production's does, staging's does not",
        "would wait on required-reviewer approval",
    ),
    # tasks.md 2.4
    RUNBOOK: ("Its Environment requires a reviewer, so the apply waits",),
    # tasks.md 2.1
    PRODUCTION_DECLARATION: ("`main-production` requires a reviewer",),
}

# tasks.md 2.6: docstrings, comments and failure messages in this suite.
RETIRED_SUITE_CLAIMS: tuple[str, ...] = (
    "The `production` Environment is gated on required-reviewer approval",
    "a production apply running with no required reviewer",
    "Prod's reviewer gate is prod's",
    "production apply awaiting its reviewer",
)


class TestNoCommittedTextSaysProductionRequiresAReviewer(unittest.TestCase):
    """DERIVED -- the proposal's "correct every committed text that describes
    production's reviewer as in force", and tasks.md 2.1 to 2.4 and 2.6, read
    against *Each Stack's Apply Runs Its Own Saved Plan*
    (`openspec/specs/iac-cicd-pipeline/spec.md`): "**No stack's Environment is
    required to require a reviewer.**"

    One test per file, so each is selectable on its own and a failure names
    the file to open.
    """

    def _assert_states_none(self, name: str, phrases: Sequence[str]) -> None:
        stated = phrases_stated(tracked_text(name), phrases)
        self.assertEqual(
            [],
            stated,
            f"{name} still states that production's Environment requires a reviewer, "
            "which has not been true since that reviewer was removed; say what holds "
            f"for every stack, conditionally where it depends on a setting: {stated}",
        )

    def test_agents_md_no_longer_says_production_waits_for_a_human(self) -> None:
        """DERIVED -- tasks.md 2.2."""
        self._assert_states_none(AGENTS_FILE, RETIRED_CLAIMS[AGENTS_FILE])

    def test_the_readme_no_longer_says_production_requires_a_reviewer(self) -> None:
        """DERIVED -- tasks.md 2.3."""
        self._assert_states_none(README, RETIRED_CLAIMS[README])

    def test_the_rebuild_runbook_no_longer_says_the_apply_waits_for_a_reviewer(self) -> None:
        """DERIVED -- tasks.md 2.4."""
        self._assert_states_none(RUNBOOK, RETIRED_CLAIMS[RUNBOOK])

    def test_the_production_declaration_no_longer_says_it_requires_a_reviewer(self) -> None:
        """DERIVED -- tasks.md 2.1."""
        self._assert_states_none(PRODUCTION_DECLARATION, RETIRED_CLAIMS[PRODUCTION_DECLARATION])

    def test_this_suites_prose_no_longer_says_production_requires_a_reviewer(self) -> None:
        """DERIVED -- tasks.md 2.6. This module names the phrases in order to
        forbid them, and is the one module of the suite not read."""
        offences = []
        for name in tracked_names():
            if not (name.startswith(SUITE_PREFIX) and name.endswith(".py")):
                continue
            if name == THIS_MODULE:
                continue
            for phrase in phrases_stated(tracked_text(name), RETIRED_SUITE_CLAIMS):
                offences.append(f"{name}: {phrase!r}")
        self.assertEqual(
            [],
            offences,
            "a module of this suite still states, in a docstring, comment or failure "
            "message, that production's Environment requires a reviewer. Re-word the "
            f"prose only; no assertion moves: {offences}",
        )


# --------------------------------------------------------------------------
# 3. Two citations the change re-points by name
# --------------------------------------------------------------------------

BACKUP_REQUIREMENT = "No Store on Any Host Holds Data Requiring Backup"
BACKUP_REQUIREMENT_PATH = "openspec/specs/iac-safety-hardening/spec.md"
APPLY_REQUIREMENT = "Each Stack's Apply Runs Its Own Saved Plan"


class TestTheReplacedRequirementsAreCitedByTheirNewNames(unittest.TestCase):
    """The two committed files whose citation of a renamed requirement is part
    of what they are obliged, or tasked, to say."""

    def test_the_rebuild_runbook_derives_its_losses_from_the_renamed_backup_requirement(
        self,
    ) -> None:
        """SPECIFIED -- *A Host's Rebuild Procedure Is Recorded, and Its
        Rehearsal State With It* (`openspec/specs/iac-server-lifecycle/spec.md`),
        as modified: the document "SHALL state which contents come back and
        which do not, deriving that from *No Store on Any Host Holds Data
        Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`)", and
        scenario "A store the rebuilt host held does not come back".

        Where in the runbook the citation sits -- before the destroy step -- is
        asserted by the runbook's own module; this asserts only the name it
        cites, and the capability path beside it."""
        text = tracked_text(RUNBOOK)
        self.assertTrue(
            states(text, BACKUP_REQUIREMENT),
            f"{RUNBOOK} does not cite *{BACKUP_REQUIREMENT}*, the requirement its "
            "account of what a rebuild loses is obliged to derive from",
        )
        self.assertTrue(
            states(text, BACKUP_REQUIREMENT_PATH),
            f"{RUNBOOK} does not give {BACKUP_REQUIREMENT_PATH}, the capability path "
            "a requirement citation carries in this repository",
        )

    def test_the_production_declaration_cites_the_renamed_apply_requirement(self) -> None:
        """DERIVED -- tasks.md 2.1: the `github_environment` comment says what
        still gates the apply, "citing *Each Stack's Apply Runs Its Own Saved
        Plan*"."""
        self.assertTrue(
            states(tracked_text(PRODUCTION_DECLARATION), APPLY_REQUIREMENT),
            f"{PRODUCTION_DECLARATION} does not cite *{APPLY_REQUIREMENT}*, the "
            "requirement that states what bounds an apply its Environment does not pause",
        )


# --------------------------------------------------------------------------
# 4. The retired scenario title
#
# DERIVED. Scenario titles are outside the retired-requirement sweep, so nothing
# else reads this one. The two backlog entries this change closes at archive
# are excused by their own paths: tasks.md 3.1 and 4.3 leave them as they are
# until the archive deletes them, and a work pull request must be able to pass
# with them present. Once they are deleted the excuse matches no file.
# --------------------------------------------------------------------------

RETIRED_SCENARIO_TITLE = "Merge does not apply immediately"
OPENSPEC_PREFIX = "openspec/"
TITLE_EXCUSED: tuple[str, ...] = (
    THIS_MODULE,
    "docs/backlog/rename-the-requirements-that-read-narrower-than-they-are.md",
    "docs/backlog/say-production-is-no-longer-reviewer-gated.md",
)


def title_citations(
    files: Mapping[str, str], title: str, excused: Sequence[str] = TITLE_EXCUSED
) -> list[str]:
    return sorted(
        path
        for path, text in files.items()
        if not path.startswith(OPENSPEC_PREFIX)
        and path not in excused
        and states(text, title)
    )


class TestTheRetiredScenarioTitleIsNotCited(unittest.TestCase):
    """DERIVED -- the `REMOVED` block of the apply requirement: the scenario
    "was false from that date and is retitled", and tasks.md 3.2 and 4.3, which
    sweep it from this suite's docstrings and pass it to the sweep's reader so
    that a wrapped citation is caught too."""

    def test_no_file_outside_openspec_cites_the_retired_scenario_title(self) -> None:
        """DERIVED -- see the class docstring."""
        files = {name: tracked_text(name) for name in tracked_names()}
        self.assertIn(README, files, "the tracked tree was not read")
        cited = title_citations(files, RETIRED_SCENARIO_TITLE)
        self.assertEqual(
            [],
            cited,
            f"these files cite the scenario {RETIRED_SCENARIO_TITLE!r}, which said the "
            "apply pauses for a required reviewer and no longer exists; cite "
            "\"The apply waits only on its own Environment's protection rules\" "
            f"instead: {cited}",
        )


# --------------------------------------------------------------------------
# 5. iac-server-lifecycle / Conditional Server Creation, and
#    iac-data-volumes / Conditional Volume Creation
#
# "Every stack SHALL expose a boolean variable that controls whether its server
# module creates any resources", and "Every stack that declares a volume SHALL
# expose a boolean variable that controls whether its volume module creates any
# resources". Both name `main-production` and `main-staging` as stacks that do.
#
# The read: a module is identified by its `source` ending in `modules/server` or
# `modules/volume`; whether it creates anything is its `count` or `for_each`;
# the toggle is a variable of `type = bool` that expression references. A
# volume's toggle must be its OWN -- a bool its server module's expression does
# not also reference -- or it is not a volume toggle at all.
# --------------------------------------------------------------------------

STACKS_PREFIX = "terraform/stacks/"
NAMED_STACKS = ("main-production", "main-staging")

BLOCK_OPENING = re.compile(r'^\s*(module|variable)\s+"([^"]+)"\s*\{', re.MULTILINE)
SOURCE = re.compile(r'^\s*source\s*=\s*"([^"]*)"', re.MULTILINE)
CREATION = re.compile(r"^\s*(?:count|for_each)\s*=\s*(.+)$", re.MULTILINE)
BOOL_TYPE = re.compile(r"^\s*type\s*=\s*bool\s*$", re.MULTILINE)
VARIABLE_REFERENCE = re.compile(r"\bvar\.([A-Za-z_][A-Za-z0-9_]*)")


def _uncommented(text: str) -> str:
    kept = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("#", "//")):
            continue
        kept.append(line)
    return "\n".join(kept)


def hcl_blocks(text: str) -> list[tuple[str, str, str]]:
    """Every top-level `module` and `variable` block, as (kind, label, body).

    Brace-matched rather than parsed, which is enough for the attributes read
    here; braces inside strings are not expected in these blocks."""
    text = _uncommented(text)
    blocks = []
    for opening in BLOCK_OPENING.finditer(text):
        depth = 0
        for index in range(opening.end() - 1, len(text)):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
                if depth == 0:
                    blocks.append((opening.group(1), opening.group(2), text[opening.end():index]))
                    break
    return blocks


def toggle_offences(stack: str, text: str) -> list[str]:
    """Why a stack's server, or its volume, has no boolean toggle of its own."""
    blocks = hcl_blocks(text)
    booleans = {
        label for kind, label, body in blocks if kind == "variable" and BOOL_TYPE.search(body)
    }

    def toggles(body: str) -> set[str]:
        creation = CREATION.search(body)
        if creation is None:
            return set()
        return set(VARIABLE_REFERENCE.findall(creation.group(1))) & booleans

    def modules(kind: str) -> list[tuple[str, str]]:
        found = []
        for block_kind, label, body in blocks:
            source = SOURCE.search(body)
            if block_kind == "module" and source and source.group(1).rstrip("/").endswith(
                f"modules/{kind}"
            ):
                found.append((label, body))
        return found

    offences = []
    servers = modules("server")
    if not servers:
        offences.append(f"{stack}: declares no server module, so there is no server for a toggle to control")
    server_toggles: set[str] = set()
    for label, body in servers:
        found = toggles(body)
        if not found:
            offences.append(
                f"{stack}: module {label!r} has no `count` or `for_each` referencing a "
                "variable of `type = bool`, so no boolean decides whether it creates anything"
            )
        server_toggles |= found
    for label, body in modules("volume"):
        own = toggles(body) - server_toggles
        if not own:
            offences.append(
                f"{stack}: module {label!r} has no boolean toggle of its own -- its "
                "`count` or `for_each` references no `type = bool` variable that the "
                "server module's does not also reference"
            )
    return offences


def stack_sources(names: Sequence[str]) -> dict[str, str]:
    """Each stack directory's tracked `.tf` files, concatenated."""
    stacks: dict[str, list[str]] = {}
    for name in sorted(names):
        if not (name.startswith(STACKS_PREFIX) and name.endswith(".tf")):
            continue
        parts = name[len(STACKS_PREFIX):].split("/")
        if len(parts) != 2:
            continue
        stacks.setdefault(parts[0], []).append(tracked_text(name))
    return {stack: "\n".join(texts) for stack, texts in stacks.items()}


class TestEveryStackExposesItsOwnToggles(unittest.TestCase):
    """SPECIFIED -- *Conditional Server Creation*
    (`openspec/specs/iac-server-lifecycle/spec.md`): "Every stack SHALL expose
    a boolean variable that controls whether its server module creates any
    resources ... `main-production` and `main-staging` each do"; and
    *Conditional Volume Creation* (`openspec/specs/iac-data-volumes/spec.md`):
    "Every stack that declares a volume SHALL expose a boolean variable that
    controls whether its volume module creates any resources".

    What `terraform plan` shows under either toggle -- the requirements'
    scenarios -- needs a Terraform binary and is not readable here.
    """

    def setUp(self) -> None:
        self.stacks = stack_sources(tracked_names())

    def test_the_stacks_the_requirements_name_are_read(self) -> None:
        """SPECIFIED -- "`main-production` and `main-staging` each do"."""
        for stack in NAMED_STACKS:
            with self.subTest(stack=stack):
                self.assertIn(stack, self.stacks)

    def test_every_stack_exposes_a_boolean_toggle_for_its_server_and_its_volume(self) -> None:
        """SPECIFIED -- see the class docstring."""
        offences = [
            offence
            for stack, text in sorted(self.stacks.items())
            for offence in toggle_offences(stack, text)
        ]
        self.assertEqual([], offences, "; ".join(offences))


# --------------------------------------------------------------------------
# 6. iac-host-configuration / Host Joins a Private Tailnet for Non-Operator SSH
#    Access, and Unprivileged Operator Accounts Support Interactive Host
#    Inspection
#
# "Ansible SHALL join every host this repository configures to a private
# tailnet", and "operator accounts on each host this repository configures".
# What a role does on a host is Molecule's to assert; which hosts the playbook
# applies it to is a static read, and is this. A role entry is narrowed when its
# own condition, or an enclosing block's, names a host or a group, or when the
# play applying it names one environment's group as its hosts.
# --------------------------------------------------------------------------

PLAYBOOK = "ansible/playbooks/host-baseline.yml"
EVERY_HOST_ROLES = ("tailscale", "ops_user")
HOST_NARROWING = re.compile(
    r"group_names|inventory_hostname|groups\[|production|staging|\bprod\b|environment",
    re.IGNORECASE,
)
SINGLE_GROUP_HOSTS = {"production", "prod", "main-production", "staging", "main-staging"}
ROLE_TASK_KEYS = (
    "include_role",
    "import_role",
    "ansible.builtin.include_role",
    "ansible.builtin.import_role",
)


def _conditions(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return " and ".join(str(item) for item in value)
    return str(value)


def _role_tasks(tasks: object, inherited: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if not isinstance(tasks, list):
        return found
    for task in tasks:
        if not isinstance(task, dict):
            continue
        condition = " and ".join(c for c in (inherited, _conditions(task.get("when"))) if c)
        for key in ("block", "rescue", "always"):
            if key in task:
                found.extend(_role_tasks(task[key], condition))
        for key in ROLE_TASK_KEYS:
            if key in task:
                spec = task[key]
                name = spec.get("name") if isinstance(spec, dict) else spec
                if name:
                    found.append((str(name), condition))
    return found


def role_applications(plays: object) -> list[tuple[str, str, str]]:
    """Every role a playbook applies, as (role, hosts, condition)."""
    applied: list[tuple[str, str, str]] = []
    if not isinstance(plays, list):
        return applied
    for play in plays:
        if not isinstance(play, dict):
            continue
        hosts = str(play.get("hosts", ""))
        for entry in play.get("roles") or []:
            if isinstance(entry, str):
                applied.append((entry, hosts, ""))
            elif isinstance(entry, dict):
                name = entry.get("role") or entry.get("name")
                if name:
                    applied.append((str(name), hosts, _conditions(entry.get("when"))))
        for section in ("pre_tasks", "tasks", "post_tasks"):
            for name, condition in _role_tasks(play.get(section), ""):
                applied.append((name, hosts, condition))
    return applied


def narrowed_role_offences(plays: object, roles: Sequence[str] = EVERY_HOST_ROLES) -> list[str]:
    """Why a role owed to every converged host is not applied to every one."""
    applications = role_applications(plays)
    offences = []
    for role in roles:
        mine = [(hosts, condition) for name, hosts, condition in applications if name == role]
        if not mine:
            offences.append(f"{role}: not applied by the playbook at all")
        for hosts, condition in mine:
            if hosts.strip().casefold() in SINGLE_GROUP_HOSTS:
                offences.append(f"{role}: applied by a play whose hosts are one group, {hosts!r}")
            if condition and HOST_NARROWING.search(condition):
                offences.append(f"{role}: applied only where {condition!r}")
    return offences


class TestTheTailnetAndOperatorRolesReachEveryConvergedHost(unittest.TestCase):
    """SPECIFIED -- *Host Joins a Private Tailnet for Non-Operator SSH Access*
    and *Unprivileged Operator Accounts Support Interactive Host Inspection*
    (`openspec/specs/iac-host-configuration/spec.md`), as modified: every host
    this repository configures, not "the prod host".

    Every scenario of both requirements is a property of a converged host and
    is Molecule's; this establishes only that the playbook does not withhold
    either role from any host it converges.
    """

    def test_the_playbook_applies_both_roles_to_every_host_it_converges(self) -> None:
        """SPECIFIED -- see the class docstring."""
        plays = yaml.safe_load(tracked_text(PLAYBOOK))
        offences = narrowed_role_offences(plays)
        self.assertEqual([], offences, "; ".join(offences))


# --------------------------------------------------------------------------
# Discriminators
#
# Several reads above are green on the tree as it stands, which a reader
# returning nothing would also be. Each test below hands a predicate material
# supplied here, on the property its check exists to assert. Labelled DERIVED:
# no scenario states them; they establish that the checks can fail.
# --------------------------------------------------------------------------


class TestTheseReadsDiscriminate(unittest.TestCase):
    # -- phrases --

    def test_a_phrase_wrapped_across_comment_lines_is_found(self) -> None:
        text = "# The stack named `main-production`\n#   requires a reviewer before it applies.\n"
        self.assertTrue(states(text, "`main-production` requires a reviewer"))

    def test_a_phrase_split_across_string_literals_is_found(self) -> None:
        text = (
            '            f"environment {x!r}. The `production` "\n'
            '            "Environment is gated on required-reviewer approval, and"\n'
        )
        self.assertTrue(
            states(text, "The `production` Environment is gated on required-reviewer approval")
        )

    def test_a_phrase_is_not_found_across_a_paragraph_break(self) -> None:
        text = "Prod's apply waits for a human\n\nto approve the saved plan.\n"
        self.assertFalse(states(text, "Prod's apply waits for a human to approve the saved plan"))

    def test_a_conditional_restatement_is_not_a_retired_claim(self) -> None:
        text = (
            "Where its Environment requires a reviewer, the apply waits for that "
            "approval; no stack's Environment requires one today."
        )
        self.assertEqual([], phrases_stated(text, RETIRED_CLAIMS[RUNBOOK]))

    # -- workflows --

    def test_reading_an_environments_protection_rules_is_reported(self) -> None:
        text = (
            "      - run: gh api repos/o/r/environments" "/main-production "
            "--jq '.protection_rules'\n"
        )
        self.assertEqual(1, len(reviewer_dependencies("w.yml", text)))

    def test_an_approval_step_of_the_workflows_own_is_reported(self) -> None:
        text = "      - uses: trstringer/manual-approval@v1\n"
        self.assertEqual(1, len(reviewer_dependencies("w.yml", text)))

    def test_a_job_conditioned_on_a_review_is_reported(self) -> None:
        text = "    if: ${{ matrix.requires_review }}\n"
        self.assertEqual(1, len(reviewer_dependencies("w.yml", text)))

    def test_prose_about_a_reviewer_and_an_environment_attachment_are_not_reported(self) -> None:
        text = (
            "# The reviewer, where an Environment requires one, reads this summary.\n"
            "    environment: ${{ matrix.github_environment }}\n"
            "      - run: echo \"so a reviewer sees the plan\" >> \"$GITHUB_STEP_SUMMARY\"\n"
        )
        self.assertEqual([], reviewer_dependencies("w.yml", text))

    # -- toggles --

    PRODUCTION = (
        'variable "server_enabled" {\n  type    = bool\n  default = true\n}\n'
        'variable "volume_enabled" {\n  type = bool\n}\n'
        'variable "location" {\n  type = string\n}\n'
        'module "server" {\n  source = "../../modules/server"\n'
        "  count  = var.server_enabled ? 1 : 0\n}\n"
        'module "volume" {\n  source = "../../modules/volume"\n'
        "  count  = var.volume_enabled ? 1 : 0\n"
        "  location = var.server_enabled ? null : var.location\n}\n"
    )

    def test_a_stack_with_both_toggles_is_accepted(self) -> None:
        self.assertEqual([], toggle_offences("s", self.PRODUCTION))

    def test_a_volume_coupled_to_its_server_with_a_toggle_of_its_own_is_accepted(self) -> None:
        coupled = self.PRODUCTION.replace(
            "var.volume_enabled ? 1 : 0", "var.volume_enabled && var.server_enabled ? 1 : 0"
        )
        self.assertEqual([], toggle_offences("s", coupled))

    def test_a_server_module_created_unconditionally_is_reported(self) -> None:
        body = self.PRODUCTION.replace("  count  = var.server_enabled ? 1 : 0\n", "", 1)
        offences = toggle_offences("s", body)
        self.assertTrue(any("'server'" in offence for offence in offences), offences)

    def test_a_toggle_that_is_not_a_boolean_is_reported(self) -> None:
        body = self.PRODUCTION.replace(
            'variable "server_enabled" {\n  type    = bool',
            'variable "server_enabled" {\n  type    = string',
        )
        offences = toggle_offences("s", body)
        self.assertTrue(any("'server'" in offence for offence in offences), offences)

    def test_a_volume_controlled_only_by_the_server_toggle_is_reported(self) -> None:
        body = self.PRODUCTION.replace("var.volume_enabled ? 1 : 0", "var.server_enabled ? 1 : 0")
        offences = toggle_offences("s", body)
        self.assertTrue(any("'volume'" in offence for offence in offences), offences)

    def test_a_stack_with_no_server_module_is_reported(self) -> None:
        body = self.PRODUCTION.replace('"../../modules/server"', '"../../modules/network"')
        offences = toggle_offences("s", body)
        self.assertTrue(any("no server module" in offence for offence in offences), offences)

    def test_a_commented_out_count_is_not_read(self) -> None:
        body = self.PRODUCTION.replace(
            "  count  = var.server_enabled ? 1 : 0\n", "  # count  = var.server_enabled ? 1 : 0\n", 1
        )
        self.assertNotEqual([], toggle_offences("s", body))

    # -- roles --

    def test_roles_applied_to_every_converged_host_are_accepted(self) -> None:
        plays = [
            {
                "hosts": "{{ target_environment }}",
                "roles": ["hardening", "tailscale", {"role": "ops_user", "tags": ["ops"]}],
            }
        ]
        self.assertEqual([], narrowed_role_offences(plays))

    def test_a_role_conditioned_on_a_group_is_reported(self) -> None:
        plays = [
            {
                "hosts": "{{ target_environment }}",
                "roles": [
                    "tailscale",
                    {"role": "ops_user", "when": "'production' in group_names"},
                ],
            }
        ]
        offences = narrowed_role_offences(plays)
        self.assertEqual(1, len(offences), offences)
        self.assertIn("ops_user", offences[0])

    def test_a_role_in_a_play_for_one_group_is_reported(self) -> None:
        plays = [{"hosts": "production", "roles": ["tailscale", "ops_user"]}]
        self.assertEqual(2, len(narrowed_role_offences(plays)))

    def test_a_role_included_inside_a_narrowed_block_is_reported(self) -> None:
        plays = [
            {
                "hosts": "{{ target_environment }}",
                "roles": ["ops_user"],
                "tasks": [
                    {
                        "when": "inventory_hostname == 'main-production'",
                        "block": [{"ansible.builtin.include_role": {"name": "tailscale"}}],
                    }
                ],
            }
        ]
        offences = narrowed_role_offences(plays)
        self.assertEqual(1, len(offences), offences)
        self.assertIn("tailscale", offences[0])

    def test_a_role_the_playbook_never_applies_is_reported(self) -> None:
        plays = [{"hosts": "all", "roles": ["tailscale"]}]
        offences = narrowed_role_offences(plays)
        self.assertEqual(["ops_user: not applied by the playbook at all"], offences)

    # -- the retired scenario title --

    def test_a_wrapped_title_citation_is_found_and_an_excused_path_is_not(self) -> None:
        files = {
            "docs/a.md": "See the scenario \"Merge does not apply\nimmediately\".\n",
            "docs/b.md": "Merge does not apply immediately.\n",
            "openspec/specs/x/spec.md": "#### Scenario: Merge does not apply immediately\n",
            ".github/tests/test_x.py": '    """scenario "Merge does not apply\n    immediately"."""\n',
            "docs/c.md": "Nothing to see.\n",
        }
        self.assertEqual(
            [".github/tests/test_x.py", "docs/a.md"],
            title_citations(files, RETIRED_SCENARIO_TITLE, excused=("docs/b.md",)),
        )


if __name__ == "__main__":
    unittest.main()
