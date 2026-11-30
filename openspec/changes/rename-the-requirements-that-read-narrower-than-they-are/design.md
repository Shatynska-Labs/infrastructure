## Context

Two backlog entries, taken together because each names the other in `design_with`:

- `say-production-is-no-longer-reviewer-gated`: on 2026-10-11 the operator removed the `main-production` GitHub Environment's required reviewer. Read from the GitHub API on 2026-11-30: both `main-production` and `main-staging` have empty `protection_rules`; the repository is public; `main` is protected with `enforce_admins: true`, required checks `validate` and `ansible-verify`, a required pull request, and `required_approving_review_count: 0`. Terraform apply, Host Converge and Platform Deploy therefore run on merge for every stack. *Gated Production Apply Applies the Reviewed Plan* still obliges `main-production` to require a reviewer, and its scenario "Merge does not apply immediately" still says the apply pauses.
- `rename-the-requirements-that-read-narrower-than-they-are`: requirement names are the citation form (`AGENTS.md`, *Citing this repository's own specifications and change records*), and several name production or "this host" while binding both stacks.

## Goals / Non-Goals

**Goals:**

- Record the decision that no stack's Environment requires a reviewer, and what bounds an apply without one.
- Make every requirement name and every committed text say what holds today about reviewers and about which hosts an obligation binds.
- Leave the archive able to derive the four retired names, so the existing sweep catches any citation this change misses.

**Non-Goals:**

- Changing any workflow, module, role or GitHub setting. The behaviour this records changed on 2026-10-11; this change only stops the repository describing the earlier state.
- Renaming scenario titles across the specifications. `sweep-the-stale-scenario-titles-and-check-them` owns that, including the two scenario titles kept below.
- Restating requirements whose reviewer language is already conditional ("a stack whose Environment requires a reviewer…"). Those stay true with no reviewer anywhere, and are listed in decision 3 so a reader can see they were read, not missed.

## Decisions

### Decision 1 — No stack requires a reviewer; the pull request is the review

The operator's decision, recorded here because it is the one the backlog entry said must not be a silent text edit: **this repository has a single operator, who reads the pull-request plan comment before merging. A second approval of the same diff by the same person after the merge added a click and no information, so merging is the approval.**

What bounds an apply without a reviewer, stated as what is enforced and what is not:

- **Enforced by repository settings:** `main` accepts changes only through a pull request, with `validate` and `ansible-verify` passing and the branch up to date, and administrators are not exempt (*Branch Protection on the Default Branch*). The PR-time plan is posted to the pull request (*Pull Request Plan Visibility*).
- **Enforced by the pipeline:** the Destroy Policy Gate refuses a production plan that destroys or replaces a protected resource unless the merged pull request carries the override label; the apply runs the saved plan that was shown, and errors rather than applies a divergent one; each stack's write token is readable only by a job attached to that stack's Environment, and never on a workstation (*Credential Scoping by Privilege*, *Write Credentials Confined to the Gated Pipeline*).
- **Enforced by Hetzner:** each stack's write token reaches one project (*Each Stack Has a Dedicated Hetzner Cloud Project*), so an apply's blast radius is its own stack.
- **Not enforced by anything:** that a human *read* the plan before merging. `required_approving_review_count` is 0, because a sole operator cannot approve their own pull request. This was equally true of the reviewer it replaces, who was the same person, so nothing is lost; it is stated so the record does not overclaim.

**One ordering is lost with the reviewer, and it is recorded here.** Approvals used to sequence workflows that a single merge starts together. Approving Host Converge before Platform Deploy is what ordered a host-created directory before a bind mount of it (`docs/bootstrap-a-new-host.md`, the converge-before-deploy passage). Without a reviewer, both start on merge and race, and a deploy that wins creates the bind source empty on the root disk, where the converge's mount then hides it. The mitigation is the operator's, not the pipeline's. Land the pull request that changes the host before the one that mounts what it creates, or re-run Platform Deploy once that converge is green. The same is true of promotion ordering (decision 4).

Two caveats are recorded with the decision. First, if the repository were made private on GitHub Free, Environment protection rules and branch protection would stop applying, and the first bullet would go with them. It is public today, and that is a property of the repository settings, not of any file. Second, reinstating a reviewer is a repository setting and needs no change to any workflow or any requirement. The restated requirements say what holds where an Environment requires a reviewer and where it requires none, and none of them states which is configured. The date and the setting live here, in this decision, rather than in normative text that a settings change would falsify.

**Scope: this repository's own stacks.** `docs/bootstrap-a-new-host.md` builds a *new* deployment for a company, where the guide's reasoning is that the person approving should not be the only person who opens pull requests. That reasoning presumes more than one person, so this decision does not overturn it. The guide keeps instructing a required reviewer on a new deployment's production Environment. It gains a sentence saying that this repository's own stacks run without one under this decision, and why that does not carry over to a company.

**Alternative considered — recording it as temporary, with a backlog entry to restore the reviewer when a second operator joins.** The operator declined. A second operator would change who can review the pull request, and that is decided when it happens.

### Decision 2 — Renames use `REMOVED` + `ADDED`, not `RENAMED`

`.github/tests/test_the_retired_requirement_names_are_gone.py` derives retired names from `## REMOVED Requirements` blocks in archived deltas. It does not read `## RENAMED`. A `RENAMED` delta would leave the four old names outside the sweep for good. `REMOVED` + `ADDED` is also the only mechanism that can retitle a scenario (`rename-the-stacks-and-their-resources`, design.md decision 2). Several scenarios in the replaced requirements need that: "Merge does not apply immediately" becomes false, and "Toggle disabled keeps the production volume" names a stack while the requirement no longer does. Each `REMOVED` block names its replacement in emphasis on a `**Migration**` line, which is the form the sweep's `_follow` resolves.

New names:

| Retired | Replacement | Capability |
|---|---|---|
| Gated Production Apply Applies the Reviewed Plan | Each Stack's Apply Runs Its Own Saved Plan | `iac-cicd-pipeline` |
| Conditional Prod Server Creation | Conditional Server Creation | `iac-server-lifecycle` |
| Conditional Prod Volume Creation | Conditional Volume Creation | `iac-data-volumes` |
| No Store on This Host Holds Data Requiring Backup | No Store on Any Host Holds Data Requiring Backup | `iac-safety-hardening` |

*Each Stack's Apply Runs Its Own Saved Plan* names what the requirement does guarantee for every stack, whatever its Environment's setting: the saved plan, per stack. It drops "Gated" and "Reviewed" because both describe an Environment setting, and the requirement states that setting is outside it.

### Decision 3 — Five names are kept and only their wording is corrected

The backlog entry listed nine names. Five of them already state their subject correctly. *Credential Scoping by Privilege* and *Write Credentials Confined to the Gated Pipeline* name a split and a confinement. "Gated" still holds: the pipeline is gated by branch protection, the Destroy Policy Gate and Environment attachment. *Data Durability for Stateful Resources* is genuinely production-only, because `main-staging` sets `backups = false`. *Host Joins a Private Tailnet for Non-Operator SSH Access* and *Unprivileged Operator Accounts Support Interactive Host Inspection* name no host. Renaming them would move every citation for no gain in accuracy, so each is `MODIFIED` where its body is narrow ("the prod host", "approval-gated", "the saved-plan approval gate") and otherwise left alone.

Reviewer language that is already conditional and stays true is **left unchanged**: *Deploy Credential Confined to the Gated Job* and the other deploy-pipeline requirements in `iac-platform-deploy-pipeline`; *Host Configuration Is Applied by a Gated Workflow*'s "pre-approval job"; *Each Stack Has a Dedicated Hetzner Cloud Project*'s scenario about an ungated stack and a reviewed one; and *Serialized Terraform Runs*' scenario "A queued plan does not cancel an apply awaiting approval", whose body speaks of waiting on protection rules; and *Each Stack's Deploy Attaches to the Environment Its Own Declaration Names* (`iac-platform-deploy-pipeline`), whose sentence "Promotion ordering is exercised at a reviewed Environment's approval" is conditional on a reviewed Environment and whose cited reason, that no stack's deploy may depend on another's, is unchanged by decision 4.

One requirement has the same defect as the four renamed and is **seen and left**: *Volume Attached to Prod Server at Creation* (`iac-data-volumes`), whose name says production while its text governs `main-staging`'s coupled volume too. The operator settled this change's rename scope at the backlog entry's list, so it is recorded as the backlog entry `rename-volume-attached-to-prod-server-at-creation` rather than taken here.

The scenario title "A version change is visible to the deploy approver" (*Shared-Stack Service Images Are Pinned to an Exact Release*) is kept for the same reason as the two above. Its body and its requirement's text are re-worded to name the merge as the decision, with the deploy's reviewer where one is required. The scenario titles "Apply job receives the read-write Hetzner token only after approval" (*Credential Scoping by Privilege*) and "Promotion ordering is exercised at the approval, not by the workflow" (*Stack and Module Folder Structure*) are also kept. A `MODIFIED` block cannot retitle a scenario, their bodies are conditional on a reviewer and true, and retitling belongs to `sweep-the-stale-scenario-titles-and-check-them`.

### Decision 4 — Promotion ordering is stated as unavailable while no stack is reviewed

*Stack and Module Folder Structure* says promotion ordering "SHALL be obtained from the reviewed stack's own approval gate". With no reviewed stack, that discipline has nothing to act on. The requirement is modified to say so: promotion ordering is available only through a stack whose Environment requires a reviewer, none does today, and a shared change therefore reaches every affected stack in the same run. The prohibition on making one stack's apply depend on another's is unchanged, because that is what this requirement exists to prevent. The operator can still get ordering by merging a change that affects staging alone before one that affects production, but that is a choice of how to split pull requests, not a pipeline property, and it is stated as such.

### Decision 5 — Every spec citation of a retired name is updated in this change

The sweep reads files outside `openspec/` only. A requirement in `openspec/specs/` that cites a retired name would survive both the sweep and the archive, and would then cite a name no specification holds, which *Source Files Cite Specifications by Path and Changes by Name* (`iac-repo-foundations`) forbids outside `openspec/` and nothing forbids inside it. So each citing requirement gets a `MODIFIED` delta whose only change is the citation: *Serialized Terraform Runs*, *Scheduled Workflows Report Their Own Liveness*, *Stack and Module Folder Structure*, three in `iac-platform-services`, *Data Durability for Stateful Resources*, *Automated Dependency Updates*, and *A Host's Rebuild Procedure Is Recorded, and Its Rehearsal State With It*. Where a requirement also needs a substantive edit, both changes go in the same block.

### Decision 6 — Files outside `openspec/` cite the new names in the work pull request

A committed file citing a requirement added by an unarchived change is the interval `AGENTS.md` accepts. The alternative is to keep the old names until the archive pull request and sweep them there. That puts a repository-wide edit into the record's pull request, which should carry only the record and backlog updates. The archive's sweep then confirms nothing was missed. The work pull request also runs the sweep test, which does not yet know these names, so the check the archive makes is the first real check. Task 4.3 therefore runs the sweep's own reader, `retired_name_offences`, over the tracked tree with the four old names passed explicitly. A literal `git grep` cannot do this job: it cannot match a name wrapped across a comment's line break, and that is how `platform/docker-compose.yml` cites one.

## Risks / Trade-offs

- **A citation is missed** → once archived, the retired-names sweep fails the record's pull request and names the file. Task 4.3's run of the sweep's reader catches it before then.
- **A `MODIFIED` block drifts from the current specification text while this change is open** → `openspec validate` compares scenario sets, not prose. The blocks are regenerated from `openspec/specs/` immediately before review and re-checked against `origin/main` before the work pull request (task 1.2).
- **The repository is made private on GitHub Free** → branch protection and Environment rules stop applying. That is recorded as a caveat in decision 1 rather than guarded, because no file in this repository can observe it.
