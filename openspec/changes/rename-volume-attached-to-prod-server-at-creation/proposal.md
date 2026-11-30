## Why

Requirement names are this repository's citation form. *Volume Attached to Prod Server at Creation* (`iac-data-volumes`) names production, but it governs both stacks' volumes. `main-staging`'s volume is coupled to its server and is attached to it at creation exactly as `main-production`'s is, and the requirement's text already speaks of "the stack's server". A citation of it therefore reads narrower than the obligation it points at. It is the defect `rename-the-requirements-that-read-narrower-than-they-are` corrected in four other names, and was left out of that change only because the operator scoped its renames to the backlog entry's list. This change takes up the backlog entry `rename-volume-attached-to-prod-server-at-creation`.

## What Changes

- Replace *Volume Attached to Prod Server at Creation* with *Volume Attached to Its Server at Creation*, carrying its text and all four scenario titles across unchanged. Only the name differs.
- Update *Conditional Volume Creation*, which cites the requirement by name, so the merged specification cites only names it holds.
- Replace every citation of the old name in committed files outside `openspec/`: two in `.github/tests/test_basis_api_durable_store.py` (both wrapped across lines) and one each in `terraform/modules/volume/tests/creation.tftest.hcl` (wrapped) and `location.tftest.hcl`. The backlog entry this change takes up names it too, and is deleted at archive (task 4.4).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-data-volumes`: *Volume Attached to Its Server at Creation* replaces *Volume Attached to Prod Server at Creation*, and the citation in *Conditional Volume Creation* names the replacement.

## Impact

- Specifications: one capability, as above. Nothing that any module, stack, workflow or role does changes.
- Committed text: comments and docstrings in the three files named above. No assertion changes.
- `.github/tests/test_the_retired_requirement_names_are_gone.py` derives the old name from this change's `REMOVED` block once it is archived, and fails on any citation the sweep missed.
- Workstream: this change advances none.
