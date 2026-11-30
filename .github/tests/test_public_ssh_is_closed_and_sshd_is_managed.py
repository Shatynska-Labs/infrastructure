"""Static-assertion tests for closing public SSH and managing `sshd`'s
authentication settings explicitly.

Derived from the delta specifications of the OpenSpec change
`close-public-ssh-and-manage-sshd-explicitly`, at the commit holding its
approved plan (`753dbea`), before any implementation of that change existed. The
path those deltas sit at is not written here: a change's artifacts move when it
is archived, and this repository's citation convention is to name the change and
the artifact in prose instead.

The deltas ADD two requirements to `iac-host-configuration` -- *Public SSH Is
Closed Outside a Host's Bootstrap* and *The SSH Daemon's Authentication Settings
Are Managed Explicitly* -- and modify two of its requirements and one of
`iac-safety-hardening`'s. Three of their scenarios are static reads of committed
files and are established here:

- *Public SSH Is Closed Outside a Host's Bootstrap*, "The environment-wide UFW
  list is never widened".
- *The SSH Daemon's Authentication Settings Are Managed Explicitly*, "The
  drop-in is validated before it is installed".
- The same requirement's "The running daemon carries the asserted
  configuration", for its ORDERING half only -- that the reload is flushed
  before the effective configuration is read. Whether the running daemon
  actually took the configuration is observed in Molecule
  (`ansible/roles/hardening/molecule/sshd-key-only/`).

Everything else this change specifies is role behaviour on a host, and is in
`ansible/roles/hardening/molecule/`, or is plan behaviour of the server module,
and is in `terraform/modules/server/tests/`. See that change's `test-plan.md`
for the scenario-to-test mapping, the baseline, the scenarios left uncovered,
the obsolete-test candidates and the assumptions taken.

Every assertion below is annotated SPECIFIED (it traces to the requirement's
SHALL text or to one of its scenarios) or DERIVED (it traces to that change's
`design.md` or `tasks.md`, or to a scoping judgment this test author made).

Why nothing here is imported from a sibling module
--------------------------------------------------
This project records no shared test arrangement for this suite, and a derived
test does not import from another test module, `test_ci_configuration.py`
included. The repository root, the tracked-file enumeration and the YAML loader
are therefore declared below, and each is listed under *Missing shared
arrangement* in that change's `test-plan.md`.

Deliberately NOT asserted: the cloud firewall's list
----------------------------------------------------
The scenario "A bootstrap's closing pull request empties the cloud firewall
list" says in its own words that it is enforced by procedure, not by a static
check: a widened `ssh_allowed_cidrs` on the trunk during a bootstrap is correct
and is indistinguishable in a committed file from one left open. Nothing here
reads any stack's `terraform.tfvars`, and a later reader adding such a check
would block the procedure that requirement prescribes.

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # or a single test, individually selectable:
    python3 -m unittest \\
        test_public_ssh_is_closed_and_sshd_is_managed.TestTheEnvironmentWideUfwListIsNeverWidened \\
        .test_every_environments_list_is_empty

Run from the repository root.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Arrangement declared locally (see the module docstring)
# --------------------------------------------------------------------------

#: The repository root: this file sits at `.github/tests/<name>.py`.
ROOT = Path(__file__).resolve().parents[2]

GROUP_VARS = "ansible/inventory/group_vars"
HARDENING_TASKS = "ansible/roles/hardening/tasks"

#: The variable whose committed value the scenario is about. SPECIFIED -- the
#: requirement names it.
SSH_LIST = "hardening_ssh_allowed_cidrs"

#: The group whose variables apply to every host, which is therefore not an
#: environment. DERIVED -- every OTHER group_vars group is read as an
#: environment's, which is true of this tree today (`production`, `staging`).
#: A tenant-axis group_vars file added later would be reported as an
#: environment lacking the list -- a loud false positive, not a silent pass --
#: and is the moment to revisit this.
ALL_GROUP = "all"

#: Where the requirement's drop-in lives. SPECIFIED in substance -- "a drop-in
#: that takes precedence over any other drop-in the image ships" -- with the
#: directory itself DERIVED from design.md Decision 5.
SSHD_DROP_IN_DIRECTORY = "/etc/ssh/sshd_config.d/"

#: Modules that install a rendered or literal file at a destination.
FILE_WRITING_MODULES = frozenset(
    {"template", "ansible.builtin.template", "copy", "ansible.builtin.copy"}
)

COMMAND_MODULES = frozenset(
    {"command", "ansible.builtin.command", "shell", "ansible.builtin.shell"}
)

META_MODULES = frozenset({"meta", "ansible.builtin.meta"})

TASK_CONTAINER_KEYS = ("block", "rescue", "always")


class _TolerantLoader(yaml.SafeLoader):
    """A safe loader that reads an application-specific tag (`!vault`,
    `!unsafe`) as an opaque scalar rather than refusing the whole file.

    An environment's `group_vars` legitimately carries vaulted values, and a
    loader that raised on them would make this check unable to read the very
    files it exists for."""


def _opaque(loader: yaml.SafeLoader, suffix: str, node: yaml.Node) -> object:
    if isinstance(node, yaml.ScalarNode):
        return {"__tagged__": f"!{suffix}", "value": loader.construct_scalar(node)}
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    return loader.construct_mapping(node, deep=True)


_TolerantLoader.add_multi_constructor("!", _opaque)


def load_yaml(text: str) -> object:
    return yaml.load(text, Loader=_TolerantLoader)  # noqa: S506 -- SafeLoader subclass


def tracked_names(root: Path = ROOT) -> list[str]:
    """Every tracked path, repository-relative.

    Tracked files rather than a walk, because a working tree holds what a
    checkout does not, and this suite's subject is the committed file. An
    unavailable enumeration fails rather than reading as an empty tree."""
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        check=True,
    )
    names = [name for name in result.stdout.decode("utf-8").split("\0") if name]
    if not names:
        raise AssertionError(f"`git ls-files` listed nothing under {root}")
    return names


def walked_names(root: Path) -> list[str]:
    """Every file under a scratch fixture tree, which is not a repository."""
    return sorted(
        str(path.relative_to(root)) for path in root.rglob("*") if path.is_file()
    )


def _is_yaml(name: str) -> bool:
    return name.endswith((".yml", ".yaml"))


# --------------------------------------------------------------------------
# "The environment-wide UFW list is never widened"
# --------------------------------------------------------------------------


def group_vars_files(root: Path, names: list[str]) -> dict[str, list[str]]:
    """Group name -> the group_vars files holding that group's variables.

    Both Ansible layouts are read: `group_vars/<group>.yml` and every YAML
    file under `group_vars/<group>/`."""
    prefix = GROUP_VARS + "/"
    groups: dict[str, list[str]] = {}
    for name in names:
        if not name.startswith(prefix) or not _is_yaml(name):
            continue
        rest = name[len(prefix):]
        parts = rest.split("/")
        group = parts[0] if len(parts) > 1 else Path(parts[0]).stem
        groups.setdefault(group, []).append(name)
    return groups


def widened_ssh_list_offences(root: Path, names: list[str]) -> list[str]:
    """Every way the committed group_vars admit public SSH, or fail to say
    they do not.

    - SPECIFIED: any group_vars file -- an environment's or `all`'s -- that
      sets the list to anything but an empty list. `all` is included because a
      value there widens every environment at once, which is the
      environment-wide widening the scenario forbids, by a larger route.
    - SPECIFIED: an environment whose group_vars do not set the list at all.
      The scenario says its list "SHALL be empty"; an unset list is not an
      empty one, and the role refuses to run without it.
    """
    offences: list[str] = []
    groups = group_vars_files(root, names)
    for group, files in sorted(groups.items()):
        defined_in: list[str] = []
        for relative in sorted(files):
            data = load_yaml((root / relative).read_text(encoding="utf-8"))
            if not isinstance(data, dict) or SSH_LIST not in data:
                continue
            defined_in.append(relative)
            value = data[SSH_LIST]
            if value != []:
                offences.append(
                    f"{relative} sets {SSH_LIST} to {value!r}; the environment-wide "
                    "list SHALL be empty, a bootstrap's range being supplied to the "
                    "workstation converge at run time instead"
                )
        if group != ALL_GROUP and not defined_in:
            offences.append(
                f"group_vars for environment {group!r} ({sorted(files)}) do not set "
                f"{SSH_LIST}; it SHALL be set, and empty"
            )
    return offences


class TestTheEnvironmentWideUfwListIsNeverWidened(unittest.TestCase):
    """ADDED requirement: Public SSH Is Closed Outside a Host's Bootstrap --
    scenario "The environment-wide UFW list is never widened".

    RED AT AUTHORING, on the committed tree: both environments' group_vars set
    the list to an operator range today. That red run is on real content; the
    fixture-driven tests below are what keeps establishing that the check can
    fail once the tree goes green."""

    def test_every_environments_list_is_empty(self) -> None:
        """SPECIFIED -- see `widened_ssh_list_offences`."""
        names = tracked_names()
        groups = group_vars_files(ROOT, names)
        environments = sorted(group for group in groups if group != ALL_GROUP)
        # Non-vacuity: a check that found no environment would pass having read
        # nothing.
        self.assertTrue(
            environments,
            f"no environment group_vars found under {GROUP_VARS}/ among tracked files",
        )
        self.assertEqual([], widened_ssh_list_offences(ROOT, names))


class TestTheWidenedListCheckDiscriminates(unittest.TestCase):
    """Fixture-driven discriminators for the check above. Each case falsifies
    the property the check exists to assert, or confirms that the posture the
    requirement prescribes is not reported."""

    def _tree(self, files: dict[str, str]) -> Path:
        root = Path(tempfile.mkdtemp(prefix="group-vars-fixture-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        for relative, text in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root

    def _offences(self, files: dict[str, str]) -> list[str]:
        root = self._tree(files)
        return widened_ssh_list_offences(root, walked_names(root))

    def test_an_empty_list_in_every_environment_is_not_reported(self) -> None:
        """SPECIFIED -- the prescribed posture passes, vaulted values beside
        it included."""
        self.assertEqual(
            [],
            self._offences(
                {
                    f"{GROUP_VARS}/all.yml": "---\nunrelated: 1\n",
                    f"{GROUP_VARS}/staging.yml": (
                        f"---\n{SSH_LIST}: []\nsecret: !vault |\n"
                        "  $ANSIBLE_VAULT;1.1;AES256\n  3132\n"
                    ),
                    f"{GROUP_VARS}/production.yml": f"---\n{SSH_LIST}: []\n",
                }
            ),
        )

    def test_an_environment_carrying_an_operator_range_is_reported(self) -> None:
        """SPECIFIED -- the widening the scenario forbids."""
        offences = self._offences(
            {
                f"{GROUP_VARS}/staging.yml": f"---\n{SSH_LIST}: []\n",
                f"{GROUP_VARS}/production.yml": (
                    f"---\n{SSH_LIST}:\n  - 198.51.100.0/24\n"
                ),
            }
        )
        self.assertEqual(1, len(offences), offences)
        self.assertIn("production.yml", offences[0])

    def test_an_environment_not_setting_the_list_is_reported(self) -> None:
        """SPECIFIED -- unset is not empty."""
        offences = self._offences(
            {
                f"{GROUP_VARS}/staging.yml": "---\nother: value\n",
                f"{GROUP_VARS}/production.yml": f"---\n{SSH_LIST}: []\n",
            }
        )
        self.assertEqual(1, len(offences), offences)
        self.assertIn("staging", offences[0])

    def test_a_range_set_for_all_groups_is_reported(self) -> None:
        """SPECIFIED -- `all` widens every environment at once."""
        offences = self._offences(
            {
                f"{GROUP_VARS}/all.yml": f"---\n{SSH_LIST}:\n  - 198.51.100.0/24\n",
                f"{GROUP_VARS}/staging.yml": f"---\n{SSH_LIST}: []\n",
            }
        )
        self.assertEqual(1, len(offences), offences)
        self.assertIn("all.yml", offences[0])

    def test_the_directory_layout_is_read_too(self) -> None:
        """DERIVED -- `group_vars/<group>/` is an equally valid Ansible layout,
        and a check reading only `<group>.yml` would pass over a widening
        moved into it."""
        offences = self._offences(
            {
                f"{GROUP_VARS}/staging/main.yml": "---\nother: value\n",
                f"{GROUP_VARS}/staging/ssh.yml": (
                    f"---\n{SSH_LIST}:\n  - 198.51.100.0/24\n"
                ),
            }
        )
        self.assertEqual(1, len(offences), offences)
        self.assertIn("staging/ssh.yml", offences[0])


# --------------------------------------------------------------------------
# The drop-in task: validated before installation, and flushed before the
# effective configuration is read
# --------------------------------------------------------------------------


def flatten_tasks(tasks: object) -> list[dict]:
    """Tasks in execution order, descending into block/rescue/always."""
    flat: list[dict] = []
    if not isinstance(tasks, list):
        return flat
    for task in tasks:
        if not isinstance(task, dict):
            continue
        if any(key in task for key in TASK_CONTAINER_KEYS):
            for key in TASK_CONTAINER_KEYS:
                flat.extend(flatten_tasks(task.get(key)))
            continue
        flat.append(task)
    return flat


def task_module(task: dict, modules: frozenset) -> tuple[str, object] | None:
    for key in task:
        if key in modules:
            return key, task[key]
    return None


def module_arguments(task: dict, value: object) -> dict:
    """A module's arguments as a mapping, whether given as a mapping, as
    free-form `k=v` text, or in a task-level `args:`."""
    arguments: dict = {}
    if isinstance(task.get("args"), dict):
        arguments.update(task["args"])
    if isinstance(value, dict):
        arguments.update(value)
    elif isinstance(value, str):
        for token in shlex.split(value):
            if "=" in token:
                key, _, item = token.partition("=")
                arguments.setdefault(key, item)
    return arguments


def drop_in_tasks(tasks: list[dict]) -> list[tuple[int, dict, dict]]:
    """Every task installing a file into sshd's drop-in directory, as
    `(position, task, arguments)`."""
    found = []
    for position, task in enumerate(tasks):
        hit = task_module(task, FILE_WRITING_MODULES)
        if hit is None:
            continue
        arguments = module_arguments(task, hit[1])
        destination = str(arguments.get("dest", arguments.get("path", "")))
        if destination.startswith(SSHD_DROP_IN_DIRECTORY):
            found.append((position, task, arguments))
    return found


def validates_with_sshd(arguments: dict) -> bool:
    """SPECIFIED -- "it SHALL carry `sshd`'s own validation of the rendered
    file": `sshd`, its test flag, and the rendered file's placeholder."""
    validate = arguments.get("validate")
    if not isinstance(validate, str):
        return False
    tokens = shlex.split(validate)
    return (
        bool(tokens)
        and Path(tokens[0]).name == "sshd"
        and "-t" in tokens
        and "%s" in tokens
    )


def reads_effective_sshd_configuration(task: dict) -> bool:
    hit = task_module(task, COMMAND_MODULES)
    if hit is None:
        return False
    arguments = module_arguments(task, hit[1])
    if isinstance(hit[1], str):
        text = hit[1]
    elif isinstance(arguments.get("argv"), list):
        text = " ".join(str(item) for item in arguments["argv"])
    else:
        text = str(arguments.get("cmd", ""))
    tokens = text.split()
    return any(Path(token).name == "sshd" for token in tokens) and "-T" in tokens


def flushes_handlers(task: dict) -> bool:
    hit = task_module(task, META_MODULES)
    return hit is not None and str(hit[1]).strip() == "flush_handlers"


def role_task_files(root: Path, names: list[str]) -> dict[str, list[dict]]:
    prefix = HARDENING_TASKS + "/"
    files: dict[str, list[dict]] = {}
    for name in sorted(names):
        if name.startswith(prefix) and _is_yaml(name):
            files[name] = flatten_tasks(
                load_yaml((root / name).read_text(encoding="utf-8"))
            )
    return files


def unvalidated_drop_in_offences(files: dict[str, list[dict]]) -> list[str]:
    offences: list[str] = []
    found = 0
    for relative, tasks in files.items():
        for _, task, arguments in drop_in_tasks(tasks):
            found += 1
            if not validates_with_sshd(arguments):
                offences.append(
                    f"{relative}: task {task.get('name', '<unnamed>')!r} installs "
                    f"{arguments.get('dest', arguments.get('path'))!r} with validate "
                    f"{arguments.get('validate')!r}; it SHALL carry sshd's own "
                    "validation of the rendered file (`sshd -t -f %s`)"
                )
    if not found:
        offences.append(
            f"no task under {HARDENING_TASKS}/ installs a file into "
            f"{SSHD_DROP_IN_DIRECTORY}; the role SHALL manage sshd through a drop-in"
        )
    return offences


def unflushed_reload_offences(files: dict[str, list[dict]]) -> list[str]:
    """DERIVED in its shape from design.md Decision 5 -- `meta:
    flush_handlers` immediately after the drop-in task, in the same file, and
    before the `sshd -T` read; SPECIFIED in substance by "sshd SHALL be
    reloaded before the effective configuration is asserted"."""
    offences: list[str] = []
    for relative, tasks in files.items():
        for position, task, _ in drop_in_tasks(tasks):
            name = task.get("name", "<unnamed>")
            if not task.get("notify"):
                offences.append(
                    f"{relative}: drop-in task {name!r} notifies no handler, so a "
                    "changed drop-in never reloads sshd"
                )
            later = tasks[position + 1:]
            read_at = next(
                (i for i, t in enumerate(later) if reads_effective_sshd_configuration(t)),
                None,
            )
            if read_at is None:
                offences.append(
                    f"{relative}: no task after drop-in task {name!r} reads sshd's "
                    "effective configuration (`sshd -T`)"
                )
                continue
            if not any(flushes_handlers(t) for t in later[:read_at]):
                offences.append(
                    f"{relative}: no `meta: flush_handlers` between drop-in task "
                    f"{name!r} and the `sshd -T` read, so the reload can be left "
                    "pending -- and lost -- when a later task fails"
                )
    return offences


class TestTheDropInIsValidatedBeforeItIsInstalled(unittest.TestCase):
    """ADDED requirement: The SSH Daemon's Authentication Settings Are Managed
    Explicitly -- scenario "The drop-in is validated before it is installed".

    RED AT AUTHORING: the role installs no drop-in today, so the existence
    limb reports. That establishes the drop-in's absence and nothing about the
    validation limb, which the fixtures below exercise."""

    def test_every_drop_in_task_carries_sshds_validation(self) -> None:
        """SPECIFIED."""
        files = role_task_files(ROOT, tracked_names())
        self.assertTrue(files, f"no task file found under {HARDENING_TASKS}/")
        self.assertEqual([], unvalidated_drop_in_offences(files))


class TestTheReloadIsFlushedBeforeTheEffectiveConfigurationIsRead(unittest.TestCase):
    """ADDED requirement: The SSH Daemon's Authentication Settings Are Managed
    Explicitly -- scenario "The running daemon carries the asserted
    configuration", ordering half. RED AT AUTHORING for the same reason as the
    class above."""

    def test_the_drop_in_notifies_and_is_flushed_before_sshd_t(self) -> None:
        """SPECIFIED in substance, DERIVED in shape -- see
        `unflushed_reload_offences`."""
        files = role_task_files(ROOT, tracked_names())
        self.assertTrue(
            any(drop_in_tasks(tasks) for tasks in files.values()),
            f"no task under {HARDENING_TASKS}/ installs a file into {SSHD_DROP_IN_DIRECTORY}",
        )
        self.assertEqual([], unflushed_reload_offences(files))


class TestTheDropInChecksDiscriminate(unittest.TestCase):
    """Fixture-driven discriminators for the two classes above."""

    SOUND = """---
- name: Install the sshd drop-in
  ansible.builtin.template:
    src: sshd-hardening.conf.j2
    dest: /etc/ssh/sshd_config.d/00-hardening.conf
    owner: root
    group: root
    mode: "0644"
    validate: /usr/sbin/sshd -t -f %s
  notify: Reload ssh

- name: Reload sshd now
  ansible.builtin.meta: flush_handlers

- name: Read the effective configuration
  ansible.builtin.command: sshd -T
  register: effective
  changed_when: false
"""

    def _files(self, text: str) -> dict[str, list[dict]]:
        return {f"{HARDENING_TASKS}/main.yml": flatten_tasks(load_yaml(text))}

    def test_the_sound_shape_is_not_reported(self) -> None:
        files = self._files(self.SOUND)
        self.assertEqual([], unvalidated_drop_in_offences(files))
        self.assertEqual([], unflushed_reload_offences(files))

    def test_a_drop_in_without_validation_is_reported(self) -> None:
        """SPECIFIED -- the property the scenario asserts."""
        text = self.SOUND.replace("    validate: /usr/sbin/sshd -t -f %s\n", "")
        self.assertEqual(1, len(unvalidated_drop_in_offences(self._files(text))))

    def test_a_validation_by_another_program_is_reported(self) -> None:
        """SPECIFIED -- "sshd's own validation"."""
        text = self.SOUND.replace("/usr/sbin/sshd -t -f %s", "visudo -cf %s")
        self.assertEqual(1, len(unvalidated_drop_in_offences(self._files(text))))

    def test_a_validation_not_reading_the_rendered_file_is_reported(self) -> None:
        """SPECIFIED -- "validation of the rendered file": `sshd -t` alone
        tests the installed configuration, not the file about to replace it."""
        text = self.SOUND.replace("/usr/sbin/sshd -t -f %s", "/usr/sbin/sshd -t")
        self.assertEqual(1, len(unvalidated_drop_in_offences(self._files(text))))

    def test_no_drop_in_at_all_is_reported(self) -> None:
        """SPECIFIED -- a check that found no task would otherwise pass having
        read nothing."""
        text = "---\n- name: Unrelated\n  ansible.builtin.debug:\n    msg: hi\n"
        self.assertEqual(1, len(unvalidated_drop_in_offences(self._files(text))))

    def test_a_drop_in_inside_a_block_is_found(self) -> None:
        """DERIVED -- a block must not hide the task from the check."""
        text = """---
- name: Manage sshd
  block:
    - name: Install the sshd drop-in
      ansible.builtin.template:
        src: sshd-hardening.conf.j2
        dest: /etc/ssh/sshd_config.d/00-hardening.conf
      notify: Reload ssh
"""
        files = self._files(text)
        self.assertEqual(1, sum(len(drop_in_tasks(t)) for t in files.values()))
        self.assertEqual(1, len(unvalidated_drop_in_offences(files)))

    def test_a_missing_flush_is_reported(self) -> None:
        """SPECIFIED in substance -- the reload SHALL precede the assertion."""
        text = self.SOUND.replace(
            "- name: Reload sshd now\n  ansible.builtin.meta: flush_handlers\n\n", ""
        )
        offences = unflushed_reload_offences(self._files(text))
        self.assertEqual(1, len(offences), offences)
        self.assertIn("flush_handlers", offences[0])

    def test_a_flush_after_the_read_is_reported(self) -> None:
        """SPECIFIED in substance -- a flush that comes after the read leaves
        the read asserting files the running daemon has not loaded."""
        flush = "- name: Reload sshd now\n  ansible.builtin.meta: flush_handlers\n\n"
        text = self.SOUND.replace(flush, "") + "\n" + flush
        self.assertEqual(1, len(unflushed_reload_offences(self._files(text))))

    def test_a_drop_in_notifying_nothing_is_reported(self) -> None:
        """SPECIFIED -- "applied by reloading sshd only when they change"."""
        text = self.SOUND.replace("  notify: Reload ssh\n", "")
        offences = unflushed_reload_offences(self._files(text))
        self.assertEqual(1, len(offences), offences)
        self.assertIn("notifies no handler", offences[0])


if __name__ == "__main__":
    unittest.main()
