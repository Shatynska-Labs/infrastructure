"""A stack's `pipeline.yml` agrees with its `terraform.tfvars` about whether it
has a server.

Written for the backlog entry `check-a-decommissioned-stack-declares-no-converge`,
taken as a fix.

`let-a-stack-opt-out-of-the-converge` made `converges_host` declared in
`pipeline.yml` rather than derived from `server_enabled`, because no workflow
reads a `.tfvars` file (that change's `design.md`, Decision 2). The cost was an
interval nothing reported: a server re-enabled without flipping the declaration
back is converged by nothing, and a decommissioned one still declared converged
fails every converge at inventory resolution. Both are a static read of two
committed files, which is what this module does.

WHAT IT ASSERTS, PER STACK
--------------------------
- `server_enabled` true (assigned, or absent and defaulted): `converges_host` is
  not `false`. Absent `converges_host` converges, so absent is accepted.
- `server_enabled` false: `converges_host` is declared `false`, and
  `deploys_platform` is not `true`.

`deploys_platform` IS COVERED IN ONE DIRECTION ONLY, AND THAT IS THE DECISION
the entry left to this fix. Decommissioning flips it with the other two (the
staging declaration says so), and a deploy row aimed at a decommissioned server
targets a tailnet peer that no longer exists -- `platform-deploy.yml` never
reads `converges_host`, so nothing else stops it before it fails late. The
converse does not hold: a stack with a server may legitimately not receive the
platform stack, which is that field's default, so a live server says nothing
about it.

THE READ
--------
`server_enabled` is read as a top-level `server_enabled = true|false` line in
`terraform.tfvars`, falling back to the `default` of its `variable` block in
the stack's `.tf` files. Any other right-hand side -- an expression, a
reference -- is refused by name rather than guessed at, since a guess could
make a disagreement pass.

WHY IT IMPORTS FROM SIBLING TEST MODULES
----------------------------------------
The readers of `pipeline.yml` and its two fields are imported rather than
copied, kept so until `share-the-static-suites-test-arrangement` gives this
suite a shared arrangement. A local copy of `converge_value` or
`platform_opt_in` would go on reading a field the modules that own it had
stopped reading, which is a worse coupling than the import.

Runner:

    python3 -m unittest discover --start-directory .github/tests
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from test_a_stack_opts_out_of_the_converge import converge_value
from test_environment_agnostic_pipeline import environment_declarations
from test_every_tfvars_assigns_its_required_variables import (
    refuse_what_cannot_be_read,
    stack_terraform_text,
)
from test_the_platform_stack_deploys_per_stack import platform_opt_in

ROOT = Path(__file__).resolve().parents[2]
VARIABLE = "server_enabled"

ASSIGNMENT = re.compile(rf"^{VARIABLE}\s*=\s*(.*?)\s*(?:#.*|//.*)?$", re.MULTILINE)
VARIABLE_BLOCK = re.compile(
    rf'^variable\s+"{VARIABLE}"\s*\{{(.*?)^\}}', re.MULTILINE | re.DOTALL
)
DEFAULT = re.compile(r"^\s*default\s*=\s*(.*?)\s*(?:#.*|//.*)?$", re.MULTILINE)


def _boolean(literal: str, source: str) -> bool:
    if literal not in ("true", "false"):
        raise AssertionError(
            f"{source} sets `{VARIABLE}` to `{literal}`, which is not a literal "
            "true or false; this module cannot tell whether the stack has a server"
        )
    return literal == "true"


def server_enabled(directory: Path) -> bool:
    """Whether the stack's committed configuration gives it a server."""
    tfvars = directory / "terraform.tfvars"
    text = tfvars.read_text(encoding="utf-8") if tfvars.is_file() else ""
    source = f"terraform/stacks/{directory.name}/terraform.tfvars"
    refuse_what_cannot_be_read(text, source)
    assigned = ASSIGNMENT.findall(text)
    if len(assigned) > 1:
        raise AssertionError(f"{source} assigns `{VARIABLE}` {len(assigned)} times")
    if assigned:
        return _boolean(assigned[0], source)
    source = f"terraform/stacks/{directory.name}/*.tf"
    block = VARIABLE_BLOCK.search(stack_terraform_text(directory))
    if block is None:
        raise AssertionError(f"{source} declares no `{VARIABLE}` variable")
    default = DEFAULT.search(block.group(1))
    if default is None:
        raise AssertionError(f"{source} declares `{VARIABLE}` without a default")
    return _boolean(default.group(1), f"{source}'s default")


def disagreements(root: Path | None = None) -> list[str]:
    """Every stack whose `pipeline.yml` contradicts its `server_enabled`."""
    base = ROOT if root is None else root
    found = []
    for name, declaration in sorted(environment_declarations(root).items()):
        if declaration.mapping is None:
            continue
        enabled = server_enabled(base / "terraform" / "stacks" / name)
        converges, _ = converge_value(declaration.mapping)
        deploys, _ = platform_opt_in(declaration.mapping)
        if enabled and converges is False:
            found.append(
                f"{name}: `{VARIABLE} = true` but `converges_host: false`, so its "
                "server is converged by nothing and nothing reports it; flip "
                "`converges_host` back in the pull request that re-enables the server"
            )
        if not enabled and converges is not False:
            found.append(
                f"{name}: `{VARIABLE} = false` but its host is still converged "
                f"(`converges_host` is {converges!r}), so every converge fails at "
                "inventory resolution on a group with no host; declare "
                "`converges_host: false`"
            )
        if not enabled and deploys is True:
            found.append(
                f"{name}: `{VARIABLE} = false` but `deploys_platform: true`, so the "
                "platform deploy targets a tailnet peer that no longer exists; "
                "declare `deploys_platform: false`"
            )
    return found


class TestADecommissionedStackDeclaresNoConverge(unittest.TestCase):
    """The backlog entry `check-a-decommissioned-stack-declares-no-converge`,
    taken as a fix."""

    def test_there_are_stacks_to_check(self) -> None:
        """The vacuity guard: the assertion below passes over no stacks."""
        declared = [d for d in environment_declarations().values() if d.mapping is not None]
        self.assertTrue(declared, "no stack under terraform/stacks/ carries a pipeline.yml")

    def test_every_stack_declares_what_its_server_state_implies(self) -> None:
        found = disagreements()
        self.assertEqual([], found, "\n".join(found))


class TestTheseReadsDiscriminate(unittest.TestCase):
    """The reads above, over fixture trees in which each disagreement holds."""

    VARIABLES = (
        f'variable "{VARIABLE}" {{\n'
        '  description = "default = false is not a default"\n'
        "  type        = bool\n"
        "  default     = true\n"
        "}\n"
    )

    def _stack(self, root: Path, tfvars: str, pipeline: str) -> Path:
        directory = root / "terraform" / "stacks" / "main-fixture"
        directory.mkdir(parents=True)
        (directory / "variables.tf").write_text(self.VARIABLES, encoding="utf-8")
        (directory / "terraform.tfvars").write_text(tfvars, encoding="utf-8")
        (directory / "pipeline.yml").write_text(
            "github_environment: main-fixture\n"
            "read_only_secret: HCLOUD_TOKEN_MAIN_FIXTURE\n"
            "target_environment: fixture\n" + pipeline,
            encoding="utf-8",
        )
        return directory

    def _disagreements(self, tfvars: str, pipeline: str) -> list[str]:
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            self._stack(root, tfvars, pipeline)
            return disagreements(root)

    def test_agreeing_declarations_pass(self) -> None:
        for tfvars, pipeline in (
            ("", ""),
            ("server_enabled = true\n", "converges_host: true\n"),
            (
                "server_enabled = false # decommissioned\n",
                "converges_host: false\ndeploys_platform: false\n",
            ),
            ("server_enabled = false\n", "converges_host: false\n"),
        ):
            with self.subTest(tfvars=tfvars, pipeline=pipeline):
                self.assertEqual([], self._disagreements(tfvars, pipeline))

    def test_each_disagreement_is_reported(self) -> None:
        for tfvars, pipeline, said in (
            ("", "converges_host: false\n", "converged by nothing"),
            ("server_enabled = true\n", "converges_host: false\n", "converged by nothing"),
            ("server_enabled = false\n", "", "still converged"),
            ("server_enabled = false\n", "converges_host: true\n", "still converged"),
            (
                "server_enabled = false\n",
                "converges_host: false\ndeploys_platform: true\n",
                "tailnet peer",
            ),
        ):
            with self.subTest(tfvars=tfvars, pipeline=pipeline):
                found = self._disagreements(tfvars, pipeline)
                self.assertEqual(1, len(found), found)
                self.assertIn(said, found[0])

    def test_the_default_is_read_when_tfvars_says_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            directory = self._stack(Path(scratch), "", "")
            (directory / "variables.tf").write_text(
                self.VARIABLES.replace("default     = true", "default     = false"),
                encoding="utf-8",
            )
            self.assertFalse(server_enabled(directory))

    def test_a_value_that_is_not_a_literal_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            directory = self._stack(Path(scratch), "server_enabled = var.x\n", "")
            with self.assertRaises(AssertionError):
                server_enabled(directory)


if __name__ == "__main__":
    unittest.main()
