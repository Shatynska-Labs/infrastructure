"""Markdown prose is not hard-wrapped.

Written for the backlog entry `assert-markdown-prose-is-not-hard-wrapped`, taken
as a fix rather than a change. `AGENTS.md` says "Do not hard-wrap prose. Keep
each paragraph on a single line whatever its length." Nothing checked it, and
hard wraps re-accumulated in every week of the project until a sweep rewrapped
72 of 211 markdown files. Under that rule any prose paragraph spanning more than
one line is a violation, so the check needs no width threshold.

WHAT IS A VIOLATION
-------------------
Two consecutive lines that are both paragraph text: each starts at column 0 and
opens no Markdown block of its own, and the first does not end in a hard line
break (two trailing spaces or a backslash). Everything where Markdown's own
structure requires a line break is exempt:

- YAML frontmatter, fenced code, HTML blocks and comments;
- indented code, at four columns, or four past a list item's content column;
- lines opening a block: headings, list items, tables, blockquotes, thematic
  breaks and setext underlines, link reference definitions;
- a run of `Label: value` lines, one fact per line. That is a record rather than
  a wrapped paragraph -- `docs/runbook-rebuild.md`'s rehearsal record is
  written that way, and so is a test plan's `Task 1.1:` list.

A list item's text is paragraph text like any other. A line continuing it, at
column 0 or at the item's content column, is a wrap; so is a wrapped paragraph
inside an item. A nested list item is not.

WHAT IS READ
------------
Every committed `.md` file except two sets:

- `openspec/changes/archive/`. An archived record is not rewritten for style
  (AGENTS.md: an archived record is corrected only to make it say what actually
  happened), and seven archived files predate this check and carry wraps. A
  live change's files are read while it is live; text added in the commit that
  archives it is not.
- The OpenSpec tool's generated files under `.claude/`. `openspec update`
  rewrites them, so a join made here would not survive; a wrap in them is the
  tool's to fix.

Comments in `.py`, `.yml`, `.sh` and `.tf` files stay wrapped and are out of
scope. This is a check, not a formatter: a formatter's prose rewrap would
rewrite style across the tree and the archived records with it.

Runner:

    python3 -m unittest discover --start-directory .github/tests
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from test_ci_configuration import ROOT, committed_files

# Path prefixes this check does not read; the docstring gives each reason.
NOT_READ = (
    "openspec/changes/archive/",
    ".claude/commands/opsx/",
    ".claude/skills/openspec-",
)

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
BLOCK_OPENER = re.compile(
    r"^(?:"
    r"#{1,6}(?:\s|$)"  # ATX heading
    r"|[-*+](?:\s|$)"  # bullet list item
    r"|\d{1,9}[.)](?:\s|$)"  # ordered list item
    r"|\|"  # table row
    r"|>"  # blockquote
    r"|<"  # HTML block
    r"|(?:-{3,}|={3,}|\*{3,}|_{3,})\s*$"  # thematic break, setext underline
    r"|\[[^\]]+\]:\s"  # link reference definition
    r")"
)
LIST_ITEM = re.compile(r"^(?P<marker>(?:[-*+]|\d{1,9}[.)])[ \t]+)(?P<text>\S.*)$")
LABELLED = re.compile(r"^\*{0,2}[A-Z][A-Za-z0-9 .'-]{0,30}\*{0,2}:(?:\s|$)")


def hard_wraps(text: str) -> list[int]:
    """The 1-based numbers of lines continuing a hard-wrapped paragraph.

    A list item's text is paragraph text, and so is a line indented to that
    item's content column (short of code depth, four further columns): a
    wrapped item, or a wrapped paragraph inside one, is flagged like any other.
    """
    lines = text.split("\n")
    start = 0
    if lines and lines[0].strip() == "---":
        for number in range(1, len(lines)):
            if lines[number].strip() in ("---", "..."):
                start = number + 1
                break
    found: list[int] = []
    fence: str | None = None
    in_comment = False
    previous: str | None = None  # the previous line, where it was paragraph text
    content_columns: list[int] = []  # content column of each open list item
    for number in range(start, len(lines)):
        line = lines[number]
        if in_comment:
            in_comment = "-->" not in line
            previous = None
            continue
        opened = FENCE.match(line)
        if fence is not None:
            if opened and opened.group(1)[0] == fence[0] and len(opened.group(1)) >= len(fence):
                fence = None
            previous = None
            continue
        if opened:
            fence = opened.group(1)
            previous = None
            continue
        if line.lstrip().startswith("<!--") and "-->" not in line:
            in_comment = True
            previous = None
            continue
        if not line.strip():
            previous = None
            continue
        indent = len(line) - len(line.lstrip())
        body = line[indent:]
        while content_columns and indent < content_columns[-1] and (indent > 0 or previous is None):
            content_columns.pop()
        if indent and not content_columns:
            previous = None  # indented code outside any list
            continue
        if content_columns and indent >= content_columns[-1] + 4:
            previous = None  # indented code inside a list item
            continue
        item = LIST_ITEM.match(body)
        if item:
            content_columns.append(indent + len(item.group("marker")))
            body = item.group("text")
            text_line = None if BLOCK_OPENER.match(body) else body
        elif BLOCK_OPENER.match(body):
            previous = None
            continue
        else:
            if previous is not None and not (LABELLED.match(previous) and LABELLED.match(body)):
                found.append(number + 1)
            text_line = body
        hard_break = line.endswith("  ") or line.endswith("\\")
        previous = None if hard_break else text_line
    return found


def checked_files() -> list[Path]:
    return [
        path
        for path in committed_files()
        if path.suffix == ".md" and not str(path.relative_to(ROOT)).startswith(NOT_READ)
    ]


class TestTheDetector(unittest.TestCase):
    """The detector flags a wrap and passes over every structural break."""

    def test_a_wrapped_paragraph_is_flagged(self):
        self.assertEqual(hard_wraps("One sentence\ncontinued here.\n"), [2])

    def test_every_continuation_line_is_flagged(self):
        self.assertEqual(hard_wraps("a\nb\nc\n\nd\n"), [2, 3])

    def test_a_wrapped_paragraph_after_a_heading_is_flagged(self):
        self.assertEqual(hard_wraps("# Title\nText\nmore\n"), [3])

    def test_single_line_paragraphs_pass(self):
        self.assertEqual(hard_wraps("First paragraph.\n\nSecond paragraph.\n"), [])

    def test_structural_breaks_pass(self):
        text = "\n".join(
            [
                "---",
                "name: x",
                "kind: fix",
                "---",
                "",
                "Text",
                "```",
                "code line",
                "code line",
                "```",
                "~~~~",
                "```",
                "still code",
                "~~~~",
                "Intro:",
                "- item",
                "  - nested item",
                "    1. deeper item",
                "",
                "  Paragraph inside the item.",
                "",
                "      indented code inside the item",
                "      more code",
                "  ```",
                "  fenced code inside the item",
                "  fenced code inside the item",
                "  ```",
                "1. item",
                "| a | b |",
                "|---|---|",
                "> quote",
                "> more",
                "<!-- comment",
                "spanning lines",
                "-->",
                "Heading",
                "=======",
                "Line with a break  ",
                "after two spaces",
                "",
                "Line with a break\\",
                "after a backslash",
                "",
                "    indented code",
                "    more code",
                "",
                "[ref]: https://example.com",
                "[other]: https://example.com",
            ]
        )
        self.assertEqual(hard_wraps(text), [])

    def test_a_run_of_labelled_lines_is_a_record(self):
        text = "Last rehearsed: never\nDuration: 57 minutes\nTask 1.1: something\n"
        self.assertEqual(hard_wraps(text), [])

    def test_a_label_followed_by_wrapped_prose_is_flagged(self):
        self.assertEqual(hard_wraps("Note: this sentence\nwraps onto a second line.\n"), [2])

    def test_a_wrapped_list_item_is_flagged(self):
        self.assertEqual(hard_wraps("- a list item that\n  wraps onto here\n"), [2])

    def test_a_lazily_continued_list_item_is_flagged(self):
        self.assertEqual(hard_wraps("- item\nlazy one\nlazy two\n"), [2, 3])

    def test_a_wrapped_paragraph_inside_a_list_item_is_flagged(self):
        self.assertEqual(hard_wraps("- item\n\n  para one\n  para two\n"), [4])

    def test_a_paragraph_after_a_list_starts_fresh(self):
        self.assertEqual(hard_wraps("- item\n\nNext paragraph.\n"), [])


class TestMarkdownProseIsNotHardWrapped(unittest.TestCase):
    def test_the_read_reaches_markdown(self):
        names = {str(path.relative_to(ROOT)) for path in checked_files()}
        self.assertIn("AGENTS.md", names)
        self.assertIn("README.md", names)

    def test_the_rule_is_stated(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Do not hard-wrap prose.", agents)

    def test_no_committed_markdown_hard_wraps_prose(self):
        offences = []
        for path in checked_files():
            lines = hard_wraps(path.read_text(encoding="utf-8"))
            if lines:
                offences.append(f"{path.relative_to(ROOT)}: lines {lines}")
        self.assertEqual(
            offences,
            [],
            "markdown prose is hard-wrapped; join each paragraph onto one line "
            "(AGENTS.md, Markdown prose)",
        )


if __name__ == "__main__":
    unittest.main()
