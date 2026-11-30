## MODIFIED Requirements

### Requirement: Stack and Module Folder Structure
The repository SHALL organize Terraform configuration as stack directories under `terraform/stacks/` that consume shared, reusable code from `terraform/modules/`, rather than using git branches to represent stacks. A **stack** is one Terraform root module: one state, one Hetzner project, one blast radius. It is the unit this repository's pipeline discovers, plans, applies, drift-checks and converges, and the directory is divided by it rather than by the environment a stack belongs to. It is distinct from the shared platform Compose stack the `iac-platform-services` capability governs, which is a set of services on a host rather than a Terraform root module; where both senses could be read, this one is written as a **stack directory**.

A stack's directory name SHALL be the stack's own name, and that name SHALL NOT be assumed equal to the name of any axis it carries. A stack is a *(tenant, environment)* pair, so its name and its environment coincide only where a repository has one tenant; the environment a stack belongs to is declared rather than parsed out of the directory name (see Each Stack Declares Its Own Pipeline Configuration, `iac-cicd-pipeline`).

Stacks consume modules by relative path, which means every stack runs the same module code as of the merged commit — there is no per-stack module version pinning, and none SHALL be introduced to obtain promotion ordering.

**Promotion ordering is not a property of the apply workflow.** A merge affecting several stacks SHALL plan and apply each of them independently, each under its own GitHub Environment's protection rules, and a stack's apply SHALL NOT be made to depend on another stack's apply. Such a dependency is the mechanism this requirement previously prescribed, and it contradicts the Each Stack's Apply Runs Its Own Saved Plan requirement (iac-cicd-pipeline), which obliges that one stack's failure not withhold a correct change from another — an obligation stated there for plans and true here for the same reason.

Where promotion ordering is wanted, it SHALL be obtained from a reviewed stack's own approval gate: a reviewed stack's apply waits for a human, who can withhold approval until a lower-environment stack's apply has been observed to succeed. This is a discipline available to the approver rather than a mechanism the pipeline enforces, and it is stated as what holds rather than as what is guaranteed. **Where no affected stack's Environment requires a reviewer, no such approval exists**, and a shared change reaches every stack it affects in the same run. An operator wanting it observed in one stack first can still split it into pull requests that affect one stack each and merge them in order, but that is a choice of how to cut pull requests, not a property of the pipeline, and it SHALL NOT be obtained by making one stack's apply wait on another's.

#### Scenario: A stack directory consumes a shared module
- **WHEN** the `terraform/stacks/main-production/` configuration defines the production server
- **THEN** it SHALL do so by calling a module under `terraform/modules/` (e.g. `terraform/modules/server`) rather than duplicating resource definitions inline

#### Scenario: Adding a stack does not require restructuring
- **WHEN** a new stack is added
- **THEN** it SHALL be added as a new `terraform/stacks/<name>/` directory consuming the same shared modules, without moving or renaming existing files and without pinning a module version of its own

#### Scenario: A stack's name is not read as its environment
- **WHEN** a stack directory is named for a *(tenant, environment)* pair, such as `terraform/stacks/main-production/`
- **THEN** nothing SHALL derive that stack's environment by parsing its directory name, and the environment SHALL be read from the stack's own declaration instead

#### Scenario: A shared module change reaches every stack without an imposed order
- **WHEN** a merge changing a file under `terraform/modules/` affects two stacks
- **THEN** each stack SHALL be planned and applied under its own GitHub Environment's protection rules, and neither stack's apply SHALL be blocked by the other's outcome

#### Scenario: Promotion ordering is exercised at the approval, not by the workflow
- **WHEN** an operator wants a shared change observed in a lower-environment stack before it reaches a reviewed one
- **THEN** the reviewed stack's approval SHALL be the point at which that is exercised, by withholding it until the lower-environment stack's apply has been observed
