"""Static-assertion tests for the change `report-an-absent-tailscale-auth-key`.

Derived from that change's delta specification for `iac-host-configuration`,
before any implementation of it existed, by an author who did not read the
`tailscale` role's tasks. The path that delta sits at is not written here: a
change's artifacts move when it is archived, and this repository's citation
convention is to name the change and the artifact in prose instead. The
requirement, once archived, is *A Role's Absent Required Input Is Reported by
Name* in `openspec/specs/iac-host-configuration/spec.md`.

What this file covers, and why statically
-----------------------------------------
The role's failure path -- a host off the tailnet with no usable key -- is
observed by Molecule, under `ansible/roles/tailscale/molecule/absent-auth-key/`
and `ansible/roles/tailscale/molecule/empty-auth-key/`. The other half, scenario
"An input consumed only under a condition is not demanded when that condition
does not hold", needs a host already on a real tailnet, which no container can
be (the change's design.md, Decision 4). So it is asserted here, as structure:
the check and the join are gated by one fact, set once, after the status read
and before both, and nothing before the check reads the key. That establishes
that the check cannot fire where the join would not run; it does not establish
what the role does on a joined host.

Every assertion is annotated SPECIFIED (it traces to the delta's SHALL text or
a scenario) or DERIVED (it traces to the change's `design.md` or `tasks.md`).
Each check is a function over a tasks file, and `TestTheChecksCanFail` runs
every one over fixtures this file builds, so a pass over the committed role is
known to be capable of failing.

Arrangement is declared in this file rather than imported from
`test_ci_configuration.py` or any other test module: this suite has no shared
test arrangement (AGENTS.md, Testing).

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # or one test, individually selectable:
    python3 -m unittest discover --start-directory .github/tests \\
        -p test_the_auth_key_check_shares_the_join_condition.py -k \\
        TestTheCheckAndTheJoinShareOneCondition.test_the_join_is_gated_by_the_fact_alone

Run from the repository root.
"""

from __future__ import annotations

import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Arrangement, declared locally
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

TASKS = Path("ansible/roles/tailscale/tasks/main.yml")

# DERIVED -- the fact name is fixed by the change's tasks.md section 1 and
# design.md Decision 1; the delta says only that the condition is "stated once".
FACT = "tailscale_join_required"
# DERIVED -- the input's name is the role's own (proposal.md, design.md).
KEY = "tailscale_auth_key"
# DERIVED -- the register the status read already carries (design.md Context).
STATUS_REGISTER = "tailscale_status_check"

ASSERT_ACTIONS = {"assert", "ansible.builtin.assert", "ansible.legacy.assert"}
SET_FACT_ACTIONS = {"set_fact", "ansible.builtin.set_fact", "ansible.legacy.set_fact"}
COMMAND_ACTIONS = {
    "command",
    "shell",
    "ansible.builtin.command",
    "ansible.builtin.shell",
    "ansible.legacy.command",
    "ansible.legacy.shell",
}

# Keys of a task that are not its action. Everything else is the action.
TASK_KEYWORDS = {
    "name", "when", "register", "become", "become_user", "become_method",
    "vars", "tags", "notify", "changed_when", "failed_when", "no_log",
    "ignore_errors", "loop", "loop_control", "with_items", "until", "retries",
    "delay", "environment", "check_mode", "diff", "delegate_to", "run_once",
    "listen", "args", "timeout", "throttle", "any_errors_fatal",
    "module_defaults", "collections", "debugger", "ignore_unreachable",
}
BLOCK_KEYS = ("block", "rescue", "always")


class _TolerantLoader(yaml.SafeLoader):
    """A safe loader that reads Ansible's own tags (`!vault`, `!unsafe`) as
    plain values rather than refusing the whole document."""


def _construct_tagged(loader, tag_suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


_TolerantLoader.add_multi_constructor("!", _construct_tagged)


def load_tasks(path: Path) -> list[dict]:
    """The file's tasks in execution order, with blocks flattened. A block's
    own `when` is carried onto the tasks inside it, as Ansible inherits it."""
    document = yaml.load(path.read_text(encoding="utf-8"), Loader=_TolerantLoader)
    if not isinstance(document, list):
        raise AssertionError(f"{path} is not a YAML list of tasks")
    flattened: list[dict] = []

    def walk(entries, inherited_when):
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            if any(key in entry for key in BLOCK_KEYS):
                when = inherited_when + as_list(entry.get("when"))
                for key in BLOCK_KEYS:
                    walk(entry.get(key), when)
                continue
            task = dict(entry)
            if inherited_when:
                task["when"] = inherited_when + as_list(entry.get("when"))
            flattened.append(task)

    walk(document, [])
    return flattened


def as_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return list(value)
    return [value]


def action_of(task: dict) -> tuple[str, object]:
    for key, value in task.items():
        if key not in TASK_KEYWORDS:
            return key, value
    return "", None


def strings_in(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for key, item in value.items() for s in strings_in(key) + strings_in(item)]
    if isinstance(value, list):
        return [s for item in value for s in strings_in(item)]
    return [] if value is None else [str(value)]


def references(task: dict, name: str, *, excluding_name: bool = True) -> bool:
    """Whether any value of the task, other than its `name`, mentions `name`."""
    body = {k: v for k, v in task.items() if not (excluding_name and k == "name")}
    return any(name in text for text in strings_in(body))


def is_join(task: dict) -> bool:
    action, args = action_of(task)
    if action not in COMMAND_ACTIONS:
        return False
    words = " ".join(strings_in(args) + strings_in(task.get("args"))).split()
    return any(a == "tailscale" and b == "up" for a, b in zip(words, words[1:]))


def is_key_check(task: dict) -> bool:
    action, args = action_of(task)
    return action in ASSERT_ACTIONS and KEY in " ".join(strings_in(args))


def sets_fact(task: dict) -> bool:
    action, args = action_of(task)
    if action in SET_FACT_ACTIONS and isinstance(args, dict) and FACT in args:
        return True
    return task.get("register") == FACT


def when_is_exactly_the_fact(task: dict) -> bool:
    conditions = [str(c).strip() for c in as_list(task.get("when"))]
    return conditions == [FACT]


def describe(task: dict) -> str:
    return repr(task.get("name", "<unnamed task>"))


# --------------------------------------------------------------------------
# Checks, each over a tasks file so a fixture can be read instead. Each
# returns the offences it found; an empty list is a pass.
# --------------------------------------------------------------------------


def _one(tasks: list[dict], predicate, what: str) -> tuple[int | None, list[str]]:
    found = [i for i, task in enumerate(tasks) if predicate(task)]
    if len(found) != 1:
        return None, [f"expected exactly one {what}, found {len(found)}"]
    return found[0], []


def join_gate_offences(path: Path) -> list[str]:
    """SPECIFIED -- "That condition SHALL be stated once in the role and
    referenced by both the check and the consuming step". The join's `when:`
    being exactly the fact is DERIVED (tasks.md 1.3, design.md Decision 1)."""
    tasks = load_tasks(path)
    index, offences = _one(tasks, is_join, "task invoking `tailscale up`")
    if offences:
        return offences
    if not when_is_exactly_the_fact(tasks[index]):
        return [
            f"the join {describe(tasks[index])} is gated by "
            f"{tasks[index].get('when')!r}, not by `{FACT}` alone"
        ]
    return []


def check_gate_offences(path: Path) -> list[str]:
    """SPECIFIED -- the check decides "under exactly the condition that decides
    whether the step runs", and that condition is referenced, not restated."""
    tasks = load_tasks(path)
    index, offences = _one(tasks, is_key_check, f"`assert` task on `{KEY}`")
    if offences:
        return offences
    if not when_is_exactly_the_fact(tasks[index]):
        return [
            f"the check {describe(tasks[index])} is gated by "
            f"{tasks[index].get('when')!r}, not by `{FACT}` alone"
        ]
    return []


def fact_placement_offences(path: Path) -> list[str]:
    """SPECIFIED -- "stated once". After the status read, which is how "the
    condition can only be decided from host state the role's own earlier
    tasks establish" (the MAY clause); before both, since both reference it.
    The register name is DERIVED (design.md Context)."""
    tasks = load_tasks(path)
    fact, offences = _one(tasks, sets_fact, f"task setting `{FACT}`")
    if offences:
        return offences
    found = []
    status = [i for i, t in enumerate(tasks) if t.get("register") == STATUS_REGISTER]
    if not status:
        found.append(f"no task registers `{STATUS_REGISTER}`")
    elif not all(i < fact for i in status):
        found.append(f"`{FACT}` is set before the task registering `{STATUS_REGISTER}`")
    for predicate, what in ((is_key_check, "the check"), (is_join, "the join")):
        later = [i for i, t in enumerate(tasks) if predicate(t)]
        if later and not all(fact < i for i in later):
            found.append(f"`{FACT}` is set after {what}")
    return found


def check_precedes_join_offences(path: Path) -> list[str]:
    """SPECIFIED -- "it SHALL still precede the consuming step"."""
    tasks = load_tasks(path)
    check, offences = _one(tasks, is_key_check, f"`assert` task on `{KEY}`")
    join, more = _one(tasks, is_join, "task invoking `tailscale up`")
    if offences or more:
        return offences + more
    return [] if check < join else ["the check on the key does not precede the join"]


def early_reference_offences(path: Path) -> list[str]:
    """SPECIFIED -- "a role SHALL NOT be made to demand it on such a run": a
    task before the check that reads the key would read it on a run that does
    not join. Bounded to tasks before the check by tasks.md 1.3 (DERIVED)."""
    tasks = load_tasks(path)
    check, offences = _one(tasks, is_key_check, f"`assert` task on `{KEY}`")
    if offences:
        return offences
    return [
        f"{describe(task)} references `{KEY}` before the check"
        for task in tasks[:check]
        if references(task, KEY)
    ]


def diagnostic_disclosure_offences(path: Path) -> list[str]:
    """SPECIFIED -- "Where the consuming step suppresses its own output ... the
    diagnostic SHALL NOT disclose the input's value". Read statically as: no
    Jinja expression in the check's messages mentions the key. DERIVED form."""
    tasks = load_tasks(path)
    check, offences = _one(tasks, is_key_check, f"`assert` task on `{KEY}`")
    if offences:
        return offences
    _, args = action_of(tasks[check])
    args = args if isinstance(args, dict) else {}
    messages = [args.get(k) for k in ("fail_msg", "msg", "success_msg")]
    found = []
    for text in strings_in([m for m in messages if m is not None]):
        position = 0
        while (start := text.find("{{", position)) != -1:
            end = text.find("}}", start)
            expression = text[start : end if end != -1 else len(text)]
            if KEY in expression:
                found.append(f"the check's message interpolates {expression.strip()} }}}}")
            position = start + 2
    return found


CHECKS = (
    join_gate_offences,
    check_gate_offences,
    fact_placement_offences,
    check_precedes_join_offences,
    early_reference_offences,
    diagnostic_disclosure_offences,
)


# --------------------------------------------------------------------------
# The committed role
# --------------------------------------------------------------------------


class TestTheCheckAndTheJoinShareOneCondition(unittest.TestCase):
    """MODIFIED requirement: A Role's Absent Required Input Is Reported by
    Name -- scenario "An input consumed only under a condition is not demanded
    when that condition does not hold", read over the `tailscale` role, and
    the SHALL text on stating the condition once."""

    path = ROOT / TASKS

    def test_the_tasks_file_exists(self) -> None:
        self.assertTrue(self.path.is_file(), f"{TASKS} is not a file")

    def test_the_join_is_gated_by_the_fact_alone(self) -> None:
        self.assertEqual([], join_gate_offences(self.path))

    def test_the_check_is_gated_by_the_fact_alone(self) -> None:
        self.assertEqual([], check_gate_offences(self.path))

    def test_the_fact_is_set_once_after_the_status_read_and_before_both(self) -> None:
        self.assertEqual([], fact_placement_offences(self.path))

    def test_the_check_precedes_the_join(self) -> None:
        self.assertEqual([], check_precedes_join_offences(self.path))

    def test_nothing_before_the_check_reads_the_key(self) -> None:
        self.assertEqual([], early_reference_offences(self.path))

    def test_the_diagnostic_interpolates_nothing_from_the_key(self) -> None:
        self.assertEqual([], diagnostic_disclosure_offences(self.path))


# --------------------------------------------------------------------------
# Fixture-driven discriminators
# --------------------------------------------------------------------------

STATUS_READ = """\
- name: Check current tailnet connection status
  ansible.builtin.command: tailscale status --json
  register: tailscale_status_check
  changed_when: false
  failed_when: false
"""

SET_FACT = """\
- name: Decide whether the host must join
  ansible.builtin.set_fact:
    tailscale_join_required: >-
      {{ tailscale_status_check.rc != 0
         or (tailscale_status_check.stdout | from_json).BackendState != 'Running' }}
"""

CHECK = """\
- name: Require an auth key for the join
  ansible.builtin.assert:
    that:
      - tailscale_auth_key is defined
      - tailscale_auth_key is string
      - tailscale_auth_key | trim | length > 0
    fail_msg: >-
      tailscale_auth_key was not supplied; pass -e tailscale_auth_key=...
  when: tailscale_join_required
"""

JOIN = """\
- name: Bring the host onto the tailnet
  ansible.builtin.command: tailscale up --authkey={{ tailscale_auth_key }}
  no_log: true
  when: tailscale_join_required
"""

DUPLICATED_JOIN = """\
- name: Bring the host onto the tailnet
  ansible.builtin.command: tailscale up --authkey={{ tailscale_auth_key }}
  no_log: true
  when:
    - tailscale_status_check.rc != 0
       or (tailscale_status_check.stdout | from_json).BackendState != 'Running'
"""


class TestTheChecksCanFail(unittest.TestCase):
    """Each check above run over a tasks file this test writes: once over a
    conforming one, where it must pass, and once over a copy broken in the one
    way it exists to catch, where it must fail. The three mutations tasks.md
    1.3 names are here, plus one per remaining check."""

    def run_over(self, text: str) -> Path:
        scratch = tempfile.TemporaryDirectory(prefix="tailscale-join-fixture-")
        self.addCleanup(scratch.cleanup)
        path = Path(scratch.name) / "main.yml"
        path.write_text("---\n" + textwrap.dedent(text), encoding="utf-8")
        return path

    def test_every_check_passes_a_conforming_role(self) -> None:
        path = self.run_over(STATUS_READ + SET_FACT + CHECK + JOIN)
        for check in CHECKS:
            with self.subTest(check=check.__name__):
                self.assertEqual([], check(path))

    def test_a_conforming_role_whose_join_sits_in_a_block_passes(self) -> None:
        path = self.run_over(
            STATUS_READ
            + SET_FACT
            + CHECK
            + "- name: Join\n  block:\n"
            + textwrap.indent(JOIN, "    ")
        )
        for check in CHECKS:
            with self.subTest(check=check.__name__):
                self.assertEqual([], check(path))

    def test_the_expression_duplicated_onto_the_join_is_reported(self) -> None:
        path = self.run_over(STATUS_READ + SET_FACT + CHECK + DUPLICATED_JOIN)
        self.assertNotEqual([], join_gate_offences(path))

    def test_the_check_restating_the_condition_is_reported(self) -> None:
        restated = CHECK.replace(
            "when: tailscale_join_required",
            "when: tailscale_status_check.rc != 0",
        )
        path = self.run_over(STATUS_READ + SET_FACT + restated + JOIN)
        self.assertNotEqual([], check_gate_offences(path))

    def test_the_check_after_the_join_is_reported(self) -> None:
        path = self.run_over(STATUS_READ + SET_FACT + JOIN + CHECK)
        self.assertNotEqual([], check_precedes_join_offences(path))

    def test_the_fact_set_twice_is_reported(self) -> None:
        path = self.run_over(STATUS_READ + SET_FACT + SET_FACT + CHECK + JOIN)
        self.assertNotEqual([], fact_placement_offences(path))

    def test_the_fact_set_before_the_status_read_is_reported(self) -> None:
        path = self.run_over(SET_FACT + STATUS_READ + CHECK + JOIN)
        self.assertNotEqual([], fact_placement_offences(path))

    def test_the_fact_set_after_the_check_is_reported(self) -> None:
        path = self.run_over(STATUS_READ + CHECK + SET_FACT + JOIN)
        self.assertNotEqual([], fact_placement_offences(path))

    def test_a_missing_check_is_reported(self) -> None:
        path = self.run_over(STATUS_READ + SET_FACT + JOIN)
        self.assertNotEqual([], check_gate_offences(path))
        self.assertNotEqual([], early_reference_offences(path))

    def test_the_key_read_before_the_check_is_reported(self) -> None:
        early = """\
- name: Note the key's length
  ansible.builtin.debug:
    msg: "{{ tailscale_auth_key | length }}"
"""
        path = self.run_over(STATUS_READ + early + SET_FACT + CHECK + JOIN)
        self.assertNotEqual([], early_reference_offences(path))

    def test_a_key_condition_folded_into_the_fact_is_reported(self) -> None:
        folded = SET_FACT.replace(
            "!= 'Running' }}",
            "!= 'Running' and tailscale_auth_key is defined }}",
        )
        path = self.run_over(STATUS_READ + folded + CHECK + JOIN)
        self.assertNotEqual([], early_reference_offences(path))

    def test_a_diagnostic_interpolating_the_key_is_reported(self) -> None:
        disclosing = CHECK.replace(
            "pass -e tailscale_auth_key=...",
            "got '{{ tailscale_auth_key }}'",
        )
        path = self.run_over(STATUS_READ + SET_FACT + disclosing + JOIN)
        self.assertNotEqual([], diagnostic_disclosure_offences(path))


if __name__ == "__main__":
    unittest.main()
