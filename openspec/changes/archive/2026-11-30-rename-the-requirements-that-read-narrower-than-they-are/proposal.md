## Why

Requirement names are this repository's citation form, and four of them name production or "this host" alone although two stacks are now bound by them — so a citation reads as narrower than the obligation it points at. One of those four, *Gated Production Apply Applies the Reviewed Plan*, is also false in substance: on 2026-10-11, at the operator's request, the `main-production` GitHub Environment's required reviewer was removed, and Terraform apply, Host Converge and Platform Deploy have run on merge without approval since. The specification, `AGENTS.md`, `README.md`, the runbooks and `terraform/stacks/main-production/pipeline.yml` still describe that reviewer as in force. This change takes up the backlog entries `rename-the-requirements-that-read-narrower-than-they-are` and `say-production-is-no-longer-reviewer-gated` together, because each names the other as sharing its design: the requirement the second must rewrite is the first's chief rename.

## What Changes

- Record the operator's decision that no stack's GitHub Environment requires a reviewer, why that is acceptable here, and what still bounds an apply (design.md decision 1).
- Replace *Gated Production Apply Applies the Reviewed Plan* with *Each Stack's Apply Runs Its Own Saved Plan*: every obligation carried across, the obligation that `main-production` require a reviewer dropped, and the reviewer-dependent scenarios restated so they hold whether or not an Environment requires one.
- Rename, carrying their content across with "this host"/"prod" widened to what they actually bind:
  - *Conditional Prod Server Creation* → *Conditional Server Creation* (`iac-server-lifecycle`)
  - *Conditional Prod Volume Creation* → *Conditional Volume Creation* (`iac-data-volumes`)
  - *No Store on This Host Holds Data Requiring Backup* → *No Store on Any Host Holds Data Requiring Backup* (`iac-safety-hardening`)
- Correct the wording, keeping the name, of requirements whose names are right but whose text says production, "the prod host" or "approval-gated" where it means every stack: *Credential Scoping by Privilege*, *Branch Protection on the Default Branch*, *Scheduled Workflows Report Their Own Liveness* (`iac-cicd-pipeline`); *Write Credentials Confined to the Gated Pipeline* (`iac-safety-hardening`); *Stack and Module Folder Structure* (`iac-repo-foundations`), whose promotion-ordering discipline depended on a reviewed stack existing; *Host Joins a Private Tailnet for Non-Operator SSH Access* and *Unprivileged Operator Accounts Support Interactive Host Inspection* (`iac-host-configuration`).
- Update every requirement elsewhere in the specifications that cites one of the four retired names, so the merged specification cites only names it holds.
- Sweep every committed file outside `openspec/` that cites a retired name, and correct every committed text that describes production's reviewer as in force.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-cicd-pipeline`: the apply requirement is renamed and no longer obliges `main-production` to require a reviewer; credential-scoping, branch-protection and liveness-report wording stops assuming an approval.
- `iac-repo-foundations`: promotion ordering is stated as unavailable while no stack requires a reviewer; citation of the renamed apply requirement.
- `iac-server-lifecycle`: *Conditional Server Creation* replaces *Conditional Prod Server Creation*; citations in the rebuild-procedure requirement.
- `iac-data-volumes`: *Conditional Volume Creation* replaces *Conditional Prod Volume Creation*.
- `iac-safety-hardening`: *No Store on Any Host Holds Data Requiring Backup* replaces *No Store on This Host Holds Data Requiring Backup*; wording of *Write Credentials Confined to the Gated Pipeline*; citations in *Data Durability for Stateful Resources* and *Automated Dependency Updates*, the latter also naming the merge rather than a deploy approver.
- `iac-platform-services`: citations of the renamed backup requirement in three requirements; *Shared-Stack Service Images Are Pinned to an Exact Release* names the merge, not a deploy approver, as where a version change is seen.
- `iac-host-configuration`: the tailnet and operator-account requirements bind every converged host, not "the prod host".

## Impact

- Specifications: seven capabilities, as above. No behaviour of any workflow, module or role changes; the GitHub Environment setting this records was changed on 2026-10-11 and is not changed again here.
- Committed text: `AGENTS.md`, `README.md`, `docs/runbook-rebuild.md`, `docs/bootstrap-a-new-host.md`, `docs/onboard-an-application.md`, `platform/README.md`, `platform/docker-compose.yml` (comments only), both stacks' `pipeline.yml` comments, `terraform/stacks/main-production/main.tf`, `ansible/inventory/host_vars/main-production.yml`, `ansible/roles/tailscale/tasks/main.yml`, `ansible/roles/ops_user/README.md`, `terraform/modules/volume/tests/*.tftest.hcl`, `.github/workflows/apply.yml`, `.github/tests/*.py` docstrings and messages, and `docs/backlog/` entries citing a retired name.
- `.github/tests/test_the_retired_requirement_names_are_gone.py` derives the four retired names from this change's `REMOVED` blocks once it is archived, and fails on any citation the sweep missed.
- Workstream: this change advances none.
