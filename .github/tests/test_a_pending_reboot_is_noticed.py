"""Static-assertion tests for the Ansible half of the change
`notice-a-pending-reboot-and-decide-what-does-it`.

Derived from that change's delta specification for `iac-host-configuration`,
before any implementation of it existed, by an author who read none. The path
those deltas sit at is not written here: a change's artifacts move when it is
archived, and this repository's citation convention is to name the change and
the artifact in prose instead. The requirements, once archived, are in
`openspec/specs/iac-host-configuration/spec.md`:

* *Unattended Security Updates Run Under a Declared Reboot Policy* -- scenario
  "This repository's environments declare their policies", and the
  requirement's "The declaration has no default".
* *Host Units Write Metrics Into One Shared Directory on the Root Disk* -- the
  requirement's "Ansible SHALL create it ... before any role that writes into
  it".

Every other scenario of those requirements is role behaviour on a host and is
asserted by Molecule, under `ansible/roles/hardening/molecule/` and
`ansible/roles/host_metrics/molecule/`. See the change's `test-plan.md` for the
scenario-to-test mapping, the baseline, and the per-assertion classification.

Every assertion is annotated SPECIFIED (it traces to the delta's SHALL text or
a scenario) or DERIVED (it traces to the change's `design.md` or `tasks.md`).
Each check is a function over a path, and each class that reads the committed
tree has a sibling that runs the same function over a tree the test builds,
so a pass over the real tree is known to be capable of failing.

Arrangement is declared in this file rather than imported from
`test_ci_configuration.py` or any other test module: this suite has no shared
test arrangement (AGENTS.md, Testing).

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # or one test, individually selectable:
    python3 -m unittest discover --start-directory .github/tests \\
        -p test_a_pending_reboot_is_noticed.py -k \\
        TestTheEnvironmentsDeclareTheirRebootPolicies.test_the_committed_environments_declare_their_policies

Run from the repository root.
"""

from __future__ import annotations

import re
import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Arrangement, declared locally
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

GROUP_VARS = Path("ansible/inventory/group_vars")
PLAYBOOK = Path("ansible/playbooks/host-baseline.yml")
HARDENING_DEFAULTS = Path("ansible/roles/hardening/defaults/main.yml")

# DERIVED -- the input names are design.md D1's; the delta names none.
REBOOT_FLAG = "hardening_automatic_reboot"
REBOOT_TIME = "hardening_automatic_reboot_time"

# DERIVED -- design.md D2 names the role.
METRICS_ROLE = "host_metrics"
# DERIVED -- the only role that writes into the directory in this change
# (design.md D3).
WRITING_ROLES = ("hardening",)

# SPECIFIED as "a stated ... time" of day; the HH:MM spelling is design.md D1's.
TIME_OF_DAY = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")

# DERIVED -- design.md D1 and D4: staging reboots at 03:00 UTC, and the 30-hour
# alert threshold is computed from that position.
STAGING_REBOOT_TIME = "03:00"


class _TolerantLoader(yaml.SafeLoader):
    """A safe loader that reads Ansible's own tags (`!vault`, `!unsafe`) as
    plain strings rather than refusing the whole document. A group_vars file
    carrying one vaulted value must still be readable for its plain ones."""


def _construct_tagged(loader, tag_suffix, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


_TolerantLoader.add_multi_constructor("!", _construct_tagged)


def load_yaml(path: Path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=_TolerantLoader)


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")


# --------------------------------------------------------------------------
# Checks, each over a root so a fixture tree can be read instead
# --------------------------------------------------------------------------


def reboot_policy_offences(root: Path) -> list[str]:
    """What the committed environments get wrong about their reboot policy.

    SPECIFIED -- "staging SHALL declare automatic reboots at a stated nightly
    time, and production SHALL declare none". A boolean is required as a YAML
    boolean: the string "false" is truthy in a Jinja condition, so it would
    declare the opposite of what it reads as.
    """
    offences = []
    documents = {}
    for environment in ("staging", "production"):
        path = root / GROUP_VARS / f"{environment}.yml"
        if not path.is_file():
            offences.append(f"{path.relative_to(root)} does not exist")
            continue
        document = load_yaml(path)
        if not isinstance(document, dict):
            offences.append(f"{path.relative_to(root)} is not a mapping")
            continue
        documents[environment] = document

    staging = documents.get("staging")
    if staging is not None:
        flag = staging.get(REBOOT_FLAG, "<absent>")
        if flag is not True:
            offences.append(
                f"staging declares {REBOOT_FLAG}: {flag!r}, not the boolean true"
            )
        time = staging.get(REBOOT_TIME, "<absent>")
        if not (isinstance(time, str) and TIME_OF_DAY.match(time)):
            offences.append(
                f"staging declares {REBOOT_TIME}: {time!r}, not a quoted HH:MM "
                f"time of day"
            )

    production = documents.get("production")
    if production is not None:
        flag = production.get(REBOOT_FLAG, "<absent>")
        if flag is not False:
            offences.append(
                f"production declares {REBOOT_FLAG}: {flag!r}, not the boolean "
                f"false -- absent is not 'none', it is a converge that refuses"
            )
        if REBOOT_TIME in production:
            offences.append(
                f"production declares {REBOOT_TIME}: {production[REBOOT_TIME]!r} "
                f"although it reboots never"
            )
    return offences


def staging_reboot_time(root: Path):
    document = load_yaml(root / GROUP_VARS / "staging.yml")
    return document.get(REBOOT_TIME) if isinstance(document, dict) else None


def _roles_named_by(section: str, entry) -> list[str]:
    if section == "roles":
        if isinstance(entry, str):
            return [entry]
        if isinstance(entry, dict) and isinstance(entry.get("role"), str):
            return [entry["role"]]
        return []
    if not isinstance(entry, dict):
        return []
    for module in (
        "ansible.builtin.include_role",
        "ansible.builtin.import_role",
        "include_role",
        "import_role",
    ):
        spec = entry.get(module)
        if isinstance(spec, dict) and isinstance(spec.get("name"), str):
            return [spec["name"]]
    return []


def baseline_role_order(root: Path) -> list[str]:
    """Every role the baseline playbook runs, across its plays, in order.

    Both spellings Ansible accepts in `roles:` -- a bare string and a mapping
    carrying `role:` -- and an `include_role`/`import_role` task naming one
    literally, so a role moved from `roles:` into a task list is still seen.
    Within a play, in the order Ansible runs the sections: pre_tasks, roles,
    tasks, post_tasks.
    """
    order: list[str] = []
    plays = load_yaml(root / PLAYBOOK) or []
    for play in plays if isinstance(plays, list) else []:
        if not isinstance(play, dict):
            continue
        for section in ("pre_tasks", "roles", "tasks", "post_tasks"):
            for entry in play.get(section) or []:
                order.extend(_roles_named_by(section, entry))
    return order


def role_order_offences(root: Path) -> list[str]:
    """SPECIFIED -- "Ansible SHALL create it ... before any role that writes
    into it". DERIVED -- that the creator is `host_metrics` and the writer is
    `hardening` (design.md D2, D3)."""
    order = baseline_role_order(root)
    if METRICS_ROLE not in order:
        return [f"{PLAYBOOK} does not run {METRICS_ROLE}; roles run: {order}"]
    first_creator = order.index(METRICS_ROLE)
    offences = []
    for writer in WRITING_ROLES:
        if writer not in order:
            offences.append(f"{PLAYBOOK} does not run {writer}; roles run: {order}")
        elif order.index(writer) < first_creator:
            offences.append(
                f"{PLAYBOOK} runs {writer} before {METRICS_ROLE}: {order}"
            )
    return offences


def defaulted_policy_inputs(root: Path) -> list[str]:
    """The reboot-policy inputs the hardening role's defaults give a value.

    SPECIFIED for the flag -- "The declaration has no default". DERIVED for the
    time -- design.md D1 makes it required, with no default, whenever reboots
    are on; a default time would be a window nobody chose.
    """
    path = root / HARDENING_DEFAULTS
    defaults = load_yaml(path) if path.is_file() else {}
    defaults = defaults if isinstance(defaults, dict) else {}
    return [name for name in (REBOOT_FLAG, REBOOT_TIME) if name in defaults]


# --------------------------------------------------------------------------
# The committed tree
# --------------------------------------------------------------------------


class TestTheEnvironmentsDeclareTheirRebootPolicies(unittest.TestCase):
    """Unattended Security Updates Run Under a Declared Reboot Policy --
    scenario "This repository's environments declare their policies"."""

    def test_the_committed_environments_declare_their_policies(self) -> None:
        """SPECIFIED."""
        self.assertEqual([], reboot_policy_offences(ROOT))

    def test_staging_reboots_at_the_time_the_alert_threshold_assumes(self) -> None:
        """DERIVED -- design.md D1 and D4. The scenario asks only for "a stated
        nightly time"; 03:00 is the time the 30-hour HostRebootPending
        threshold is computed from, so moving it without the threshold makes
        the alert fire on every ordinary pending reboot or never."""
        self.assertEqual(STAGING_REBOOT_TIME, staging_reboot_time(ROOT))


class TestTheRebootPolicyHasNoDefault(unittest.TestCase):
    """Unattended Security Updates Run Under a Declared Reboot Policy --
    "The declaration has no default". Molecule's `absent-reboot-policy`
    scenario observes the refusal; this keeps a default from being added in a
    run of the pipeline that does not reach Molecule."""

    def test_the_hardening_role_gives_the_policy_no_default(self) -> None:
        self.assertEqual([], defaulted_policy_inputs(ROOT))


class TestTheMetricsDirectoryIsCreatedBeforeItsWriter(unittest.TestCase):
    """Host Units Write Metrics Into One Shared Directory on the Root Disk --
    "before any role that writes into it"."""

    def test_the_baseline_playbook_runs_host_metrics_before_hardening(self) -> None:
        self.assertEqual([], role_order_offences(ROOT))


# --------------------------------------------------------------------------
# Fixture-driven discriminators: the same checks over trees built to falsify
# them, and one built to satisfy them.
# --------------------------------------------------------------------------


class _FixtureTree(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class TestTheRebootPolicyCheckDiscriminates(_FixtureTree):
    GOOD_STAGING = f"""\
        {REBOOT_FLAG}: true
        {REBOOT_TIME}: "03:00"
        """
    GOOD_PRODUCTION = f"""\
        {REBOOT_FLAG}: false
        """

    def _tree(self, staging: str, production: str) -> list[str]:
        write(self.root, f"{GROUP_VARS}/staging.yml", staging)
        write(self.root, f"{GROUP_VARS}/production.yml", production)
        return reboot_policy_offences(self.root)

    def test_a_tree_declaring_both_policies_passes(self) -> None:
        self.assertEqual([], self._tree(self.GOOD_STAGING, self.GOOD_PRODUCTION))

    def test_a_tree_carrying_a_vaulted_value_is_still_read(self) -> None:
        staging = (
            f'{REBOOT_FLAG}: true\n{REBOOT_TIME}: "03:00"\n'
            "secret: !vault |\n  $ANSIBLE_VAULT;1.1;AES256\n  6162\n"
        )
        self.assertEqual([], self._tree(staging, self.GOOD_PRODUCTION))

    def test_staging_declaring_nothing_is_caught(self) -> None:
        self.assertTrue(self._tree("other: 1\n", self.GOOD_PRODUCTION))

    def test_staging_without_a_time_is_caught(self) -> None:
        self.assertTrue(self._tree(f"{REBOOT_FLAG}: true\n", self.GOOD_PRODUCTION))

    def test_staging_with_a_malformed_time_is_caught(self) -> None:
        staging = f'{REBOOT_FLAG}: true\n{REBOOT_TIME}: "3am"\n'
        self.assertTrue(self._tree(staging, self.GOOD_PRODUCTION))

    def test_staging_declaring_no_reboots_is_caught(self) -> None:
        self.assertTrue(self._tree(f"{REBOOT_FLAG}: false\n", self.GOOD_PRODUCTION))

    def test_production_declaring_nothing_is_caught(self) -> None:
        self.assertTrue(self._tree(self.GOOD_STAGING, "other: 1\n"))

    def test_production_declaring_reboots_is_caught(self) -> None:
        production = f'{REBOOT_FLAG}: true\n{REBOOT_TIME}: "03:00"\n'
        self.assertTrue(self._tree(self.GOOD_STAGING, production))

    def test_production_declaring_false_as_a_string_is_caught(self) -> None:
        self.assertTrue(self._tree(self.GOOD_STAGING, f'{REBOOT_FLAG}: "false"\n'))

    def test_a_missing_environment_file_is_caught(self) -> None:
        write(self.root, f"{GROUP_VARS}/staging.yml", self.GOOD_STAGING)
        self.assertTrue(reboot_policy_offences(self.root))

    def test_the_staging_time_is_read_from_the_tree(self) -> None:
        self._tree(f'{REBOOT_FLAG}: true\n{REBOOT_TIME}: "04:00"\n', self.GOOD_PRODUCTION)
        self.assertNotEqual(STAGING_REBOOT_TIME, staging_reboot_time(self.root))


class TestTheNoDefaultCheckDiscriminates(_FixtureTree):
    def test_defaults_without_the_policy_pass(self) -> None:
        write(self.root, str(HARDENING_DEFAULTS), "hardening_web_allowed_cidrs: []\n")
        self.assertEqual([], defaulted_policy_inputs(self.root))

    def test_a_defaulted_flag_is_caught(self) -> None:
        write(self.root, str(HARDENING_DEFAULTS), f"{REBOOT_FLAG}: false\n")
        self.assertEqual([REBOOT_FLAG], defaulted_policy_inputs(self.root))

    def test_a_defaulted_time_is_caught(self) -> None:
        write(self.root, str(HARDENING_DEFAULTS), f'{REBOOT_TIME}: "03:00"\n')
        self.assertEqual([REBOOT_TIME], defaulted_policy_inputs(self.root))


class TestTheRoleOrderCheckDiscriminates(_FixtureTree):
    def _playbook(self, text: str) -> list[str]:
        write(self.root, str(PLAYBOOK), text)
        return role_order_offences(self.root)

    def test_host_metrics_before_hardening_passes(self) -> None:
        self.assertEqual(
            [],
            self._playbook(
                """\
                - hosts: all
                  roles:
                    - docker
                    - role: host_metrics
                    - role: hardening
                """
            ),
        )

    def test_hardening_before_host_metrics_is_caught(self) -> None:
        self.assertTrue(
            self._playbook(
                """\
                - hosts: all
                  roles:
                    - hardening
                    - host_metrics
                """
            )
        )

    def test_order_across_plays_is_read_in_play_order(self) -> None:
        self.assertTrue(
            self._playbook(
                """\
                - hosts: all
                  roles:
                    - hardening
                - hosts: all
                  roles:
                    - host_metrics
                """
            )
        )

    def test_a_playbook_without_host_metrics_is_caught(self) -> None:
        self.assertTrue(
            self._playbook(
                """\
                - hosts: all
                  roles:
                    - hardening
                """
            )
        )

    def test_a_role_run_from_a_task_is_seen(self) -> None:
        self.assertTrue(
            self._playbook(
                """\
                - hosts: all
                  tasks:
                    - ansible.builtin.include_role:
                        name: hardening
                - hosts: all
                  roles:
                    - host_metrics
                """
            )
        )


if __name__ == "__main__":
    unittest.main()
