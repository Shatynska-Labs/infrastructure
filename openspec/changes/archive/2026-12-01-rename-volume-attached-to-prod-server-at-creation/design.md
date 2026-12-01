## Context

The proposal gives the motivation. `rename-the-requirements-that-read-narrower-than-they-are` (archived 2026-11-30) set the method this change repeats, and its `design.md` gives the reasoning: decision 2 for `REMOVED` + `ADDED` over `RENAMED`, and decision 6 for checking the sweep with the retired-names reader rather than `git grep`.

## Goals / Non-Goals

**Goals:**
- Give the requirement a name as wide as its text, and leave no citation of the old name outside `openspec/`.

**Non-Goals:**
- Changing any obligation or scenario of the requirement. The text already says "the stack's server" and names each stack where they differ.
- Scenario titles. None of the four names production, and retitling scenarios belongs to `sweep-the-stale-scenario-titles-and-check-them`.
- Citations inside archived change records under `openspec/changes/archive/`. They record what each change said when it was made, and the sweep excludes `openspec/`.

## Decisions

**1. The new name is *Volume Attached to Its Server at Creation*.** "Its" names the stack's own server, which is what the text means: each stack's volume attaches to that stack's server. *Volume Attached to the Server at Creation* was considered and rejected. A stack could hold more than one server, and "the server" would then read as one particular server. *Volume Attached at Creation* was considered too. It drops what the volume is attached to, and that is the requirement's subject.

**2. `REMOVED` + `ADDED`, not `RENAMED`.** `test_the_retired_requirement_names_are_gone.py` derives the retired names only from archived `## REMOVED Requirements` blocks, so a `RENAMED` delta would leave the old name unswept. The `REMOVED` block's **Reason** and **Migration** lines name the replacement in emphasis, as the reader expects.

**3. *Conditional Volume Creation* is `MODIFIED` only to update its citation.** Its text is otherwise carried byte for byte from `openspec/specs/iac-data-volumes/spec.md` as it stands on the trunk.

**4. The sweep is checked with the retired-names reader.** Three of the four citations outside `openspec/` are wrapped across comment lines, which `git grep` cannot see. Task 3.2 runs `retired_name_offences` with the old name given explicitly. The only offence allowed is in this change's own backlog entry, which the archive deletes.

## Risks / Trade-offs

- [A citation added on the trunk while this change is open would name the old name] → The retired-names test catches it once this change is archived. Before the work pull request, task 1.2 regenerates the delta from the trunk and task 3.2 reruns the reader on the merged branch.
