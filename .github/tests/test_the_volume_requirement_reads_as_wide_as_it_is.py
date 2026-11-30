"""Static reads for the volume requirement renamed to read as wide as it is.

Derived from the delta spec of the OpenSpec change
`rename-volume-attached-to-prod-server-at-creation`, before any of its
implementation existed. The change's own artifacts are cited here by the
change's name and the artifact's name, never by path: a change's directory moves
when it is archived. Its `test-plan.md` holds the scenario accounting, the
baseline, the classification of every assertion below, and the reasons the
requirement's scenarios are left to the suites that already cover them.

What this module asserts
------------------------
The committed files outside `openspec/` that cite the requirement the change
renames cite it by its new name, *Volume Attached to Its Server at Creation*
(`openspec/specs/iac-data-volumes/spec.md`): the module docstring of
`test_basis_api_durable_store.py` and the docstring of its
`TestProductionVolumeSurvivesTheServerToggle`, and the volume module's
`creation.tftest.hcl` and `location.tftest.hcl`. DERIVED: no scenario names
these files; the obligation is the proposal's third bullet and tasks.md 2.1.

The new name is added by this change, so until it is archived it resolves to
nothing under `openspec/specs/`. That is the interval AGENTS.md accepts, and it
is written in full rather than weakened.

What no assertion here establishes
----------------------------------
That the old name is gone. It is deliberately NOT named in this module: once
the change is archived, `test_the_retired_requirement_names_are_gone.py` derives
it from the archived `REMOVED` block and forbids it in every committed file
outside `openspec/` but that module's own, this one included. A file citing
both names passes here; the retired-names sweep, and tasks.md 3.2's recorded
run of its reader before archive, are what catch that. Nor does anything here
assert what `terraform plan` shows: the requirement's scenarios are unchanged
by the rename and are covered where they were before.

Arrangement
-----------
This suite has no shared test arrangement (AGENTS.md, "Testing"). Every helper
below is declared here; a test module does not import another test module's
helpers. Each is listed under "Missing shared arrangement" in test-plan.md.

Runner
------
    python3 -m unittest discover --start-directory .github/tests

    # or this module alone, from the repository root:
    python3 -m unittest discover --start-directory .github/tests \\
        -k test_the_volume_requirement_reads_as_wide_as_it_is
"""

from __future__ import annotations

import ast
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

NEW_NAME = "Volume Attached to Its Server at Creation"

DURABLE_STORE_MODULE = ".github/tests/test_basis_api_durable_store.py"
DURABLE_STORE_CLASS = "TestProductionVolumeSurvivesTheServerToggle"
VOLUME_CREATION_TEST = "terraform/modules/volume/tests/creation.tftest.hcl"
VOLUME_LOCATION_TEST = "terraform/modules/volume/tests/location.tftest.hcl"


# --------------------------------------------------------------------------
# Reading a file, and a phrase the way a file wraps it
#
# A missing file is an assertion error, never a skip and never an empty read:
# a read that finds nothing must not report that the name is cited or absent.
#
# A phrase is found in a NORMALISED rendering: each line stripped of its
# indentation and one leading run of comment or list markers, lines joined by a
# single space, a blank line contributing a character no phrase contains (so
# nothing matches across a paragraph break), double quotes, backticks and
# asterisks removed (so a name set in emphasis or split across string literals
# still reads as one), whitespace collapsed, case folded. The phrase is
# normalised the same way, so the two always compare like for like.
# --------------------------------------------------------------------------

LEADING_MARKERS = re.compile(r'^\s*(?:[#*/\-"]+\s*)?')
BREAK = "\x00"
DROPPED = str.maketrans("", "", '"`*')


class CitingFileUnreadable(AssertionError):
    """A file this module reads is absent or unreadable."""


def read_required(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8", errors="replace")
    except OSError as error:
        raise CitingFileUnreadable(f"{path} could not be read: {error}") from None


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


def module_and_class_docstrings(source: str, class_name: str) -> tuple[str, str]:
    """The module's docstring and the named top-level class's docstring, read by
    parsing the source -- nothing is imported or executed. A missing docstring
    reads as empty; a missing class is an assertion error, since a citation
    cannot be checked in a class that is not there."""
    tree = ast.parse(source)
    module_doc = ast.get_docstring(tree, clean=False) or ""
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return module_doc, ast.get_docstring(node, clean=False) or ""
    raise CitingFileUnreadable(f"no top-level class {class_name} to read a docstring from")


# --------------------------------------------------------------------------
# iac-data-volumes / Volume Attached to Its Server at Creation
#
# DERIVED. The proposal: "Replace every citation of the old name in committed
# files outside `openspec/`: two in `.github/tests/test_basis_api_durable_store.py`
# (both wrapped across lines) and one each in
# `terraform/modules/volume/tests/creation.tftest.hcl` (wrapped) and
# `location.tftest.hcl`." Tasks.md 2.1 names the two docstrings. Each site is
# asserted to cite the new name; RED at authoring, since none does yet.
# --------------------------------------------------------------------------


class TestTheRenamedRequirementIsCitedByItsNewName(unittest.TestCase):
    """Each committed file that cites the renamed requirement cites it by the
    name that replaces the old one."""

    def test_the_durable_store_module_docstring_cites_the_new_name(self) -> None:
        module_doc, _ = module_and_class_docstrings(
            read_required(ROOT / DURABLE_STORE_MODULE), DURABLE_STORE_CLASS
        )
        self.assertTrue(
            states(module_doc, NEW_NAME),
            f"{DURABLE_STORE_MODULE}'s module docstring does not cite *{NEW_NAME}* "
            "among the requirements it traces",
        )

    def test_the_durable_store_volume_class_docstring_cites_the_new_name(self) -> None:
        _, class_doc = module_and_class_docstrings(
            read_required(ROOT / DURABLE_STORE_MODULE), DURABLE_STORE_CLASS
        )
        self.assertTrue(
            states(class_doc, NEW_NAME),
            f"{DURABLE_STORE_MODULE}'s {DURABLE_STORE_CLASS} docstring does not cite "
            f"*{NEW_NAME}*",
        )

    def test_the_volume_modules_creation_test_cites_the_new_name(self) -> None:
        self.assertTrue(
            states(read_required(ROOT / VOLUME_CREATION_TEST), NEW_NAME),
            f"{VOLUME_CREATION_TEST} does not cite *{NEW_NAME}*",
        )

    def test_the_volume_modules_location_test_cites_the_new_name(self) -> None:
        self.assertTrue(
            states(read_required(ROOT / VOLUME_LOCATION_TEST), NEW_NAME),
            f"{VOLUME_LOCATION_TEST} does not cite *{NEW_NAME}*",
        )


# --------------------------------------------------------------------------
# Fixture-driven discriminators
#
# The checks above are static reads. Each case below runs the same read over
# material supplied here, to establish that it can fail on the property it
# exists to assert.
# --------------------------------------------------------------------------


class TestTheseReadsDiscriminate(unittest.TestCase):
    def test_a_name_wrapped_across_hcl_comment_lines_is_found(self) -> None:
        text = (
            "# Traces *Volume Attached to Its Server\n"
            "# at Creation* (`openspec/specs/iac-data-volumes/spec.md`).\n"
            "run \"attached\" {\n  command = plan\n}\n"
        )
        self.assertTrue(states(text, NEW_NAME))

    def test_a_file_not_naming_it_is_reported(self) -> None:
        text = '# Traces *Conditional Volume Creation*.\nrun "x" {\n  command = plan\n}\n'
        self.assertFalse(states(text, NEW_NAME))

    def test_a_different_name_of_the_same_shape_is_not_accepted(self) -> None:
        text = "# Traces *Volume Attached to the Server at Creation*.\n"
        self.assertFalse(states(text, NEW_NAME))

    def test_a_name_split_across_a_paragraph_break_is_not_found(self) -> None:
        text = "# Volume Attached to Its Server\n\n# at Creation\n"
        self.assertFalse(states(text, NEW_NAME))

    def test_a_wrapped_module_docstring_citation_is_found(self) -> None:
        source = (
            '"""Tests.\n\n- *Conditional Volume Creation* and *Volume Attached to Its\n'
            '  Server at Creation* -- `openspec/specs/iac-data-volumes/spec.md`;\n"""\n\n'
            "class Other:\n    pass\n"
        )
        module_doc, class_doc = module_and_class_docstrings(source, "Other")
        self.assertTrue(states(module_doc, NEW_NAME))
        self.assertEqual("", class_doc)

    def test_the_class_docstring_is_read_from_the_named_class_only(self) -> None:
        source = (
            '"""Module."""\n\n'
            "class Elsewhere:\n"
            '    """*Volume Attached to Its Server at Creation*."""\n\n'
            "class Target:\n"
            '    """*Conditional Volume Creation*, *Volume Attached to Some\n'
            '    Server at Creation*."""\n'
        )
        module_doc, class_doc = module_and_class_docstrings(source, "Target")
        self.assertFalse(states(module_doc, NEW_NAME))
        self.assertFalse(states(class_doc, NEW_NAME))
        _, elsewhere_doc = module_and_class_docstrings(source, "Elsewhere")
        self.assertTrue(states(elsewhere_doc, NEW_NAME))

    def test_a_name_only_in_a_function_body_is_not_a_docstring_citation(self) -> None:
        source = (
            '"""Module."""\n\n'
            "class Target:\n"
            '    """No citation."""\n\n'
            "    def test(self):\n"
            '        message = "Volume Attached to Its Server at Creation"\n'
        )
        module_doc, class_doc = module_and_class_docstrings(source, "Target")
        self.assertFalse(states(module_doc, NEW_NAME))
        self.assertFalse(states(class_doc, NEW_NAME))

    def test_a_missing_class_fails_rather_than_passing(self) -> None:
        with self.assertRaises(AssertionError):
            module_and_class_docstrings('"""Module."""\n', "Target")

    def test_a_missing_file_fails_rather_than_passing(self) -> None:
        directory = Path(tempfile.mkdtemp(prefix="volume-requirement-"))
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        with self.assertRaises(AssertionError):
            read_required(directory / "absent.tftest.hcl")


if __name__ == "__main__":
    unittest.main()
