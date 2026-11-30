## MODIFIED Requirements

### Requirement: A Role's Absent Required Input Is Reported by Name
Where a role takes an input that has no safe default, must therefore be supplied by its caller, and is consumed on every run of that role, the role SHALL detect that the input was not supplied and fail with a diagnostic naming the input and where it is expected to be set, before any task that acts on the host runs.

The obligation is stated over inputs consumed unconditionally because those are the ones whose absence is knowable before the role acts. An input consumed only under a condition — a step skipped when the host is already in the state it would establish — is not required on a run where that step does not execute, and a role SHALL NOT be made to demand it on such a run. Such an input SHALL nonetheless be reported by name on a run where that step will execute: the role SHALL decide, before the consuming step and under exactly the condition that decides whether the step runs, whether the input was supplied, and where it was not SHALL fail with a diagnostic naming the input and how to supply it, rather than leaving the consuming step to fail. That condition SHALL be stated once in the role and referenced by both the check and the consuming step, so that the two cannot come to disagree. Where the condition can only be decided from host state the role's own earlier tasks establish, the check MAY follow those tasks; it SHALL still precede the consuming step. Where the consuming step suppresses its own output — because it carries the input as a secret — the diagnostic SHALL NOT disclose the input's value.

What counts as "not supplied" is the role's own contract, not a uniform emptiness test. A role MAY define an empty value as meaningful — a signal to discover the value, or a deliberately empty list — and where it does, an empty value is supplied and this requirement is satisfied by whatever that value then means. The obligation is that the unsupplied case is decided by the role and reported, not left to whichever task first evaluates the input.

This requirement reaches only inputs whose absence leaves the role with nothing to do but stop. Where a requirement recorded in this repository already specifies what a role SHALL do when a particular input is absent, that specification governs and this one does not apply — the existing "Host Authenticates to GHCR for Application Image Pulls" requirement, which obliges an absent registry credential to be tolerated and the login skipped rather than failed, is such a case and is unaffected by this requirement.

Such a role SHALL NOT satisfy this obligation by adopting a default value: for an input whose safe value is environment-specific — a source CIDR for a firewall rule, a block-device path, a key that grants network membership — any literal default silently substitutes a wrong answer for a stated one, which is the outcome the absence of a default exists to prevent.

Nor SHALL the obligation be treated as satisfied by an operator's ability to infer the cause from whatever error the first consuming task happens to raise. An undefined-variable error from a loop, or an index error from an empty search result, names the expression that failed rather than the decision the operator has to make, and is indistinguishable from a defect in the role itself.

#### Scenario: A required input is not supplied
- **WHEN** a role that consumes a caller-supplied input with no safe default on every run is run without that input having been supplied at all
- **THEN** the run SHALL fail with a message naming that input and how to supply it, rather than with an undefined-variable, index, or type error raised by a task that consumed it

#### Scenario: An input consumed only under a condition is not demanded when that condition does not hold
- **WHEN** a role whose only use of an input is a step that is skipped because the host is already in the state that step would establish is run without that input
- **THEN** the run SHALL converge, rather than failing for the absence of an input nothing on that run needed

#### Scenario: An empty value the role gives a meaning to is not a missing input
- **WHEN** such a role is run with the input set to an empty value that the role's own contract defines as meaningful
- **THEN** the run SHALL proceed with the meaning that role assigns the empty value, rather than reporting the input as missing

#### Scenario: The check precedes the tasks that consume the input
- **WHEN** a role whose input with no safe default is consumed on every run is run without that input
- **THEN** the run SHALL fail before any task that acts on the host has changed it, so the failure is a refusal to proceed rather than a partial application

#### Scenario: An input consumed only under a condition is not supplied on a run where that condition holds
- **WHEN** a role whose only use of an input is a step that runs because the host is not yet in the state that step establishes is run without that input supplied
- **THEN** the run SHALL fail before that step, with a message naming the input and how to supply it, rather than with whatever error — including a suppressed one — the consuming step would raise

#### Scenario: A blank value for an input the role gives no meaning to empty is not supplied
- **WHEN** such a role is run with the input set to an empty or whitespace-only string, and the role's own contract gives an empty value no meaning, on a run where the consuming step will execute
- **THEN** the run SHALL fail with the same diagnostic as when the input was not supplied at all
