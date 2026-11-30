## REMOVED Requirements

### Requirement: Gated Production Apply Applies the Reviewed Plan

**Reason**: Renamed, and the obligation that `main-production`'s GitHub Environment require a reviewer is dropped. The reviewer was removed on 2026-10-11 at the operator's request, and the name described a production-only gate and a reviewed plan that no stack now has; see design.md decision 1. The scenario "Merge does not apply immediately" was false from that date and is retitled, which a `MODIFIED` block cannot do.

**Migration**: Replaced in full by *Each Stack's Apply Runs Its Own Saved Plan* below. Every other obligation is carried across. Changed: the reviewer obligation becomes the statement that no Environment is required to have one, with what bounds an apply without one; "Merge does not apply immediately" becomes "The apply waits only on its own Environment's protection rules"; one scenario is added, "Reinstating a reviewer needs no change to the workflow"; wording that presumed an approval request now says an apply job, with the approval where an Environment requires one.

## ADDED Requirements

### Requirement: Each Stack's Apply Runs Its Own Saved Plan
`terraform apply` against a stack SHALL run only after a pull request is merged to `main`, SHALL attach to that stack's own GitHub Environment, and SHALL apply a **saved plan file produced before that Environment's protection rules were satisfied** rather than recomputing a plan afterwards. This holds whatever those rules are, including none.

Every stack's apply job SHALL declare an `environment:`. Whether that pauses for a human is a property of the GitHub Environment's protection rules — repository settings, which no file in this repository can verify — and not of the workflow. **No stack's Environment is required to require a reviewer.** Whether one does is a repository setting this requirement does not fix, and the reasoning for running without one — a single operator reads the pull-request plan before merging, so the merge is the approval and a second approval of the same diff by the same person adds nothing — is recorded with its date in the design of the change `rename-the-requirements-that-read-narrower-than-they-are` (decision 1). Where an Environment requires none, the human decision is the merge of a pull request that showed the plan (see Pull Request Plan Visibility), under Branch Protection on the Default Branch; what bounds the apply that follows is that it runs only a plan that passed every check its plan job performs, including the Destroy Policy Gate, with a write credential confined to that stack's Environment (see Credential Scoping by Privilege) and able to reach only that stack's Hetzner project (see Each Stack Has a Dedicated Hetzner Cloud Project, `iac-state-management`). A stack whose Environment requires no reviewer is gated in that sense. The workflow SHALL be the same whichever setting an Environment has, so that reinstating a reviewer is a repository setting and requires no change here.

The apply workflow SHALL be structured as two jobs per stack in a single run:

1. A **plan job** that declares no `environment:`, runs `terraform plan -out=tfplan`, writes the human-readable plan to the run's job summary, and uploads `tfplan` as a workflow artifact.
2. An **apply job** that depends on the plan job, declares that stack's `environment:`, and on satisfaction of its protection rules downloads `tfplan` and runs `terraform apply tfplan`.

This ensures that what is applied is exactly the diff the run displayed, and that a reviewer, where an Environment requires one, approves that diff rather than a promise of one. A workflow that approves first and plans afterwards gives any reviewer no diff to evaluate, and a plan computed later may differ from the one shown on the pull request due to the merge commit, intervening drift, or a provider version change.

**A stack SHALL be applied only where its own plan was produced, and a stack whose plan failed SHALL NOT prevent any other stack from being applied.** These are one obligation because a single mechanism decides both, and the two failures it stands between are opposite: an apply stage that begins for a stack with no saved plan starts that stack's apply job — and, where its Environment requires a reviewer, raises an approval request — with nothing to apply, which this requirement forbids by name; an apply stage that waits on the plan stage as a whole stops every stack when any one of them fails, so a correct change does not reach production because an unrelated stack is broken.

Declaring the apply stage dependent on the plan stage is therefore **not sufficient**, and the reason is mechanical rather than stylistic: such a dependency is scoped to the stage, not to the stack, so it cannot distinguish *this* stack's plan from another's. The set of stacks to apply SHALL instead be resolved from which stacks actually produced a saved plan.

**A stack counts as having produced a saved plan only where every check its plan job performs has passed.** The saved plan's *existence* is not that fact and SHALL NOT be substituted for it: the Destroy Policy Gate runs inside the plan job and after the plan exists, so a plan the gate refused is a plan that was produced and must not be applied. Reading existence alone would leave the gate defeated for exactly the plans it exists to stop — and where no Environment requires a reviewer, nothing after the gate would stop them either. Where the resolution is made by observing an artifact, the artifact SHALL therefore be published only after every such check has passed, and unconditionally on their having passed — never on the plan job having merely reached that point.

That resolution SHALL run outside any GitHub Environment, since it decides which Environments the run will ask for and so cannot be gated on one of them.

It SHALL fail closed in the same sense the affected-stack resolution above does, and with the same distinction: where the set can be neither read as a valid set nor read as an explicit empty one, the workflow SHALL fail with a message identifying that resolution as the cause. An **explicitly empty** planned set is not that case and SHALL NOT fail the run — a merge matching this workflow's path filter while affecting no stack reaches the apply stage with nothing to apply, and that is the correct outcome rather than an error.

The apply stage SHALL NOT reach its conclusion through the plan stage's aggregate result. A dependency whose outcome propagates the plan stage's result reinstates exactly the coupling this obligation removes, and does so while every other part of the mechanism appears correct — the resolution runs, the set is right, and the apply stage is skipped anyway.

The apply workflow SHALL be triggered only by pushes that can affect the Terraform configuration, identified by a workflow-level path filter. **A stack SHALL enter the run only where the merge could affect that stack**, determined by the same path rule the Pull Request Plan Visibility requirement states: a change under `terraform/modules/` affects every stack, a change under `terraform/stacks/<name>/` affects only that stack. A merge that cannot change a stack's infrastructure SHALL NOT start that stack's apply job, and so SHALL NOT raise its Environment approval request where one is required. An approval prompt that appears with nothing to approve trains the approver to grant it without reading, which defeats the gate it exists to enforce; out-of-band divergence remains covered by scheduled drift detection rather than by an apply per merge.

The set of affected stacks SHALL be resolved fail-closed, and this workflow runs on `push`, where no pull-request diff is available and the base of the comparison may be absent — a first push to a branch, a force-push, or a merge whose `before` commit no longer resolves. Where that set cannot be determined, the workflow SHALL fail with a message identifying the resolution as the cause. Resolving it to the empty set instead would apply nothing for a merge that did change infrastructure, report a green run, and leave the divergence to be found by the next nightly drift sweep.

This path filter is permissible **only** because the apply workflow is not a required status check. Any workflow that is registered as a required check SHALL NOT be path-filtered at the workflow level — see the Required Status Checks Report on Every Pull Request requirement, whose constraint is the opposite of this one and takes precedence for those workflows. There is more than one such workflow, and the constraint holds of each.

Because a saved plan file stores sensitive values in cleartext, the `tfplan` artifact SHALL be treated as a secret: retention SHALL be set to the shortest workable period, the artifact SHALL be named per stack so that one stack's plan cannot be applied to another, and the artifact SHALL NOT be produced in a public repository without symmetric encryption using a key held in repository secrets.

#### Scenario: The apply waits only on its own Environment's protection rules
- **WHEN** a pull request changing `terraform/stacks/main-production/` is merged to `main`
- **THEN** the apply job SHALL attach to the `main-production` GitHub Environment and SHALL run `terraform apply` once that Environment's protection rules are satisfied — immediately, where they require no reviewer — applying the saved plan that stack's plan job produced

#### Scenario: Reinstating a reviewer needs no change to the workflow
- **WHEN** a stack's GitHub Environment is given a required reviewer, or has one removed
- **THEN** no file under `.github/workflows/` SHALL need to change for the apply job to wait for that reviewer, or to stop waiting

#### Scenario: A merge affecting one environment raises no other environment's approval
- **WHEN** a pull request changing only `terraform/stacks/main-staging/` is merged to `main`
- **THEN** no `main-production` Environment approval SHALL be requested, and the `main-production` stack SHALL NOT be planned or applied by that run

#### Scenario: A shared module change reaches every environment
- **WHEN** a pull request changing a file under `terraform/modules/` is merged to `main`
- **THEN** each stack SHALL be planned and applied under its own GitHub Environment's protection rules

#### Scenario: A plan its own gate refused is not applied
- **WHEN** a stack's plan job produces a plan and then fails one of that job's own checks, such as the Destroy Policy Gate
- **THEN** that stack SHALL NOT be applied and SHALL NOT raise its Environment's approval request, because a plan that exists is not thereby a plan that passed

#### Scenario: One environment's failed plan does not block another's apply
- **WHEN** a merge affects two stacks and one of them fails to plan
- **THEN** the other stack SHALL still be applied under its own GitHub Environment's protection rules, and no approval SHALL be requested for the stack whose plan failed

#### Scenario: An unresolvable set of planned environments fails the run
- **WHEN** which stacks produced a saved plan cannot be determined
- **THEN** the workflow SHALL fail with a message identifying that resolution as the cause, and SHALL NOT proceed as though no stack had been planned

#### Scenario: Reviewer sees the exact diff before approving
- **WHEN** an apply job is pending approval
- **THEN** the completed plan job's summary SHALL already display the full plan output for the merge commit and identify which stack it belongs to, so the reviewer can read the pending changes before granting approval

#### Scenario: Applied changes match the approved plan
- **WHEN** the apply job runs, after whatever approval its Environment requires — none, where it requires no reviewer
- **THEN** it SHALL apply the saved `tfplan` artifact produced by the plan job for that same stack, and SHALL error rather than apply divergent changes if remote state has changed since that plan was saved

#### Scenario: Apply credentials are inaccessible before approval
- **WHEN** an apply workflow run is pending approval
- **THEN** the read-write `HCLOUD_TOKEN` scoped to that stack's GitHub Environment SHALL NOT be readable by the workflow job until approval is granted

#### Scenario: An unresolvable set of affected environments fails the run
- **WHEN** a merge's set of affected stacks cannot be determined, because the resolution step did not conclude or produced a value that is neither a valid set nor an explicit empty one
- **THEN** the workflow SHALL fail with a message identifying that resolution as the cause, and SHALL NOT proceed as though no stack were affected

#### Scenario: A merge that cannot change infrastructure raises no approval request
- **WHEN** a pull request changing only documentation, Ansible or platform files is merged to `main`
- **THEN** the apply workflow SHALL NOT run, and no Environment approval SHALL be requested

## MODIFIED Requirements

### Requirement: Credential Scoping by Privilege
Authentication secrets SHALL be split by privilege so that automatically-running jobs (PR-time and scheduled `terraform plan`) only ever have read-only access to Hetzner Cloud, while write access is confined to the apply job attached to that stack's GitHub Environment. This split SHALL hold per stack: a job planning one stack SHALL NOT hold a credential capable of writing to any stack.

For each stack, two Hetzner Cloud API tokens SHALL be provisioned — a **Read Only** token and a **Read & Write** token — and placed as follows, relying on GitHub resolving an environment-scoped secret ahead of a repository-scoped secret of the same name (a job declaring `environment: <name>` receives that Environment's value; any other job receives the repository value):

| Secret | Location | Value |
|---|---|---|
| The read-only secret named by the stack's own pipeline declaration | Repository secret | That stack's Read Only Hetzner token |
| `HCLOUD_TOKEN` | That stack's GitHub Environment secret | That stack's Read & Write Hetzner token |
| `TF_API_TOKEN` | Repository secret | HCP Terraform token (unsplit — see iac-state-management) |
| `TF_API_TOKEN` | Each stack's GitHub Environment secret | Same HCP Terraform token value, kept as a separate secret so a future privilege split needs no workflow changes |

Each stack's GitHub Environment SHALL define `HCLOUD_TOKEN`. GitHub resolves an *absent* Environment secret to the repository secret of the same name rather than failing, so an Environment that omits it supplies whatever the repository holds under that name — at more than one stack, a different stack's token, and therefore a different Hetzner project. An apply job SHALL establish that the token it resolved is not the repository-scoped `HCLOUD_TOKEN`, and SHALL fail rather than apply where it is. The comparison is against that name specifically, because that is what GitHub falls back to — not against whatever secret the stack declares as its read-only one, which coincides with it for at most one stack and would leave the guard passing wherever the hazard is real.

The read-only secret is named **per stack** rather than shared, because a repository secret holds one value: a single repository-scoped `HCLOUD_TOKEN` cannot carry a distinct read-only token for each stack, and a plan job cannot reach an Environment-scoped secret without declaring an `environment:`, which the rule below forbids. Its name comes from the stack's own declaration (see Each Stack Declares Its Own Pipeline Configuration) rather than from workflow text.

`TF_API_TOKEN` (HCP Terraform access) is placed using the same repository/Environment secret pair for structural consistency, but SHALL NOT be assumed to carry the same privilege split — see the HCP Terraform Access via a Static Token, Unsplit by Privilege requirement in the iac-state-management capability, which is the actual source of truth for what that token can and cannot do.

`HCLOUD_TOKEN` and the per-stack read-only secrets SHALL NOT be organization-wide or admin-level credentials, and the Read Only/Read & Write split remains the load-bearing privilege boundary for this pipeline, precisely because `TF_API_TOKEN` is currently unsplit by necessity (see iac-state-management).

This requirement governs where the tokens live *inside GitHub*. Confining the Read & Write token so that it never reaches a workstation — where the workspace's Local execution mode would let it bypass this pipeline entirely — is specified by the Write Credentials Confined to the Gated Pipeline requirement in the iac-safety-hardening capability.

**No job that runs `terraform plan` SHALL declare an `environment:`.** Doing so would both block the job on that Environment's protection rules — making every pull request require an approval click where those rules require a reviewer — and resolve `HCLOUD_TOKEN` to the write-capable token in an ungated job, defeating the split entirely. This holds for every stack, including one whose Environment requires no reviewer: the credential consequence does not depend on whether the gate pauses.

#### Scenario: Plan jobs receive only a read-only Hetzner token
- **WHEN** a PR-time or scheduled `terraform plan` job runs without declaring an `environment:`
- **THEN** its Hetzner token SHALL resolve to the repository-scoped Read Only secret named by that stack's own declaration, which cannot create, modify, or destroy Hetzner resources

#### Scenario: A plan job holds no credential for another environment
- **WHEN** a plan job runs for one stack
- **THEN** the token it resolves SHALL grant no access to any other stack's Hetzner resources

#### Scenario: An Environment omitting the write token does not apply with another's
- **WHEN** an apply job runs for a stack whose GitHub Environment does not define `HCLOUD_TOKEN`, so the value resolves to the repository-scoped secret instead
- **THEN** the job SHALL fail before applying, rather than authenticating against whichever Hetzner project that repository-scoped token belongs to

#### Scenario: Apply job receives the read-write Hetzner token only after approval
- **WHEN** the apply job for a stack runs after that stack's GitHub Environment protection rules are satisfied
- **THEN** its `HCLOUD_TOKEN` SHALL resolve to that Environment's Read & Write token, and that token SHALL NOT be readable by any job that has not passed those rules

#### Scenario: Pull request validation requires no manual approval
- **WHEN** a pull request opens and the validation and plan workflow runs
- **THEN** it SHALL execute to completion without pausing for any GitHub Environment approval, for every stack it plans

### Requirement: Branch Protection on the Default Branch
The `main` branch SHALL be protected such that changes arrive only via pull request: direct pushes and force-pushes SHALL be rejected, branch deletion SHALL be rejected, a pull request SHALL be required, and the status checks named below SHALL be required to pass before merge. The protection SHALL apply to administrators, and SHALL require a branch to be up to date with `main` before it merges.

The required status check contexts SHALL be `validate`, from `pr-validation.yml`, and `ansible-verify`, from `ansible-verify.yml`. Each names a job whose name is a literal in its workflow; neither names a job whose name is generated from a matrix, per the requirement above.

Requiring a branch to be up to date means an Ansible pull request re-runs the Molecule suite after each trunk update. That cost is accepted: the alternative is merging Ansible changes against a trunk they were never verified against.

Registering a context is repository settings rather than repository content, so nothing in this repository can verify that it happened — the pipeline's own test suite makes no network call. What that suite SHALL assert instead is that each named workflow is shaped so that it can be registered safely: no workflow-level path filter, and a literal job name to register. It SHALL NOT be written so as to imply it has established more than that.

Every other safeguard in this capability — plan review, the destroy-policy gate, and the saved-plan apply — assumes changes reach `main` through a pull request. Without branch protection, a direct push to `main` bypasses all of them and triggers an apply. While no stack's GitHub Environment requires a reviewer (see Each Stack's Apply Runs Its Own Saved Plan), the pull request is the only point at which a human decides that a change reaches a stack, so this protection is that decision's only enforcement rather than one of two.

#### Scenario: Direct push to main is rejected
- **WHEN** a developer attempts to push a commit directly to `main`
- **THEN** the push SHALL be rejected, requiring the change to go through a pull request

#### Scenario: Pull request with failing checks cannot merge
- **WHEN** a pull request's validation workflow fails
- **THEN** the pull request SHALL be blocked from merging until the checks pass

#### Scenario: Every registered context names a literal job
- **WHEN** the workflow behind each registered required status check is read
- **THEN** the job that context names SHALL carry a literal `name:`, containing no GitHub Actions expression

### Requirement: Serialized Terraform Runs
Workflows that run `terraform apply` against a stack SHALL declare a GitHub Actions `concurrency` group per stack with `cancel-in-progress: false`, so that runs queue rather than overlap or cancel each other.

The group SHALL be derived from the stack's own identity, so that two stacks do not share one, and SHALL be declared **at job level** on the jobs that plan and apply a stack. A workflow-level `concurrency` declaration cannot read a per-stack value, so a workflow covering more than one stack cannot express this requirement there. State is per stack, so a run against one stack contends with nothing in another; a shared group would serialize them for no reason and make a slow apply in one stack delay another.

**Within the apply workflow, its plan job and its apply job SHALL NOT share a group.** This sentence is about that workflow alone; a plan run on a pull request or on the drift schedule is not serialized by this requirement at all, and SHALL NOT be placed in either group — the nightly drift plan in particular runs with `-lock=false` precisely so that it contends with nothing.

Declaring the group per job rather than per workflow costs the run its atomicity over that group: the group is acquired twice with a gap between, so a shared one no longer holds a run's plan and its apply together and buys neither of this requirement's two scenarios above, both of which are about applies. What it does buy is a hazard. GitHub cancels a *previously pending* job in a group when a new one queues, so — **where a job awaiting its Environment's protection rules counts as pending for this purpose, which this repository has not established** — a plan job sharing its stack's apply group can cancel an apply that is waiting for its reviewer. An approved change would then never reach the cloud, and would do so as a *cancellation* rather than as a failure, which no alarm here reads.

The separation is chosen rather than the experiment, and the reasoning is recorded so the unestablished premise is not later read as settled: separating the groups is correct under **both** answers. Where a waiting apply is pending, separation removes a silent-loss path; where it is not, separation costs only the stale plan described below. The experiment would establish whether that cost is necessary, not whether the separation is right. Applies contend with applies; plans contend with plans.

The cost of that separation is stated rather than left to be discovered: a plan computed while another run's apply is pending may be stale by the time it reaches its own apply, and SHALL then be refused. That refusal is the Each Stack's Apply Runs Its Own Saved Plan requirement's scenario "Applied changes match the approved plan" working exactly as specified — loud, after an approval was granted, and correctable by re-running. It is preferred to a silently cancelled apply, which is the same change not reaching production with nothing said at all.

State locking alone prevents concurrent state mutation but does not prevent two runs from applying out of order — the later merge's apply may acquire the lock first and be overwritten by the earlier one.

#### Scenario: Two merges in quick succession apply in order
- **WHEN** two pull requests affecting the same stack are merged to `main` within a short interval
- **THEN** the second apply run SHALL queue until the first completes, and SHALL NOT cancel it or run concurrently with it

#### Scenario: Two environments do not queue behind each other
- **WHEN** an apply against one stack is in progress and an apply against a different stack begins
- **THEN** the second SHALL proceed without waiting on the first

#### Scenario: A queued plan does not cancel an apply awaiting approval
- **WHEN** an apply against a stack is waiting on that stack's protection rules and a later merge's plan for the same stack is queued
- **THEN** the queued plan SHALL NOT cancel or displace the waiting apply, because the two do not share a concurrency group

### Requirement: Scheduled Workflows Report Their Own Liveness
Every workflow in this repository triggered by `schedule:` SHALL report the outcome of each scheduled run to an **external** observer that raises an alarm when the report does not arrive. Reporting a failure is not sufficient on its own and SHALL NOT be treated as satisfying this requirement: the observer SHALL alarm on **silence**, so that a run that failed, a run killed mid-flight, and a run that never started at all are equally visible.

The second of those is the one no failure-triggered mechanism can reach. GitHub disables schedule-triggered workflows after 60 days of repository inactivity — the condition the *Scheduled Drift Detection* requirement in this capability already names, and for which the README carries a manual re-enable procedure — and a disabled workflow emits no failure, no run and no notification. A mechanism that only reacts to red runs reports a disabled workflow as healthy forever.

The observer SHALL NOT be a workflow in this repository. A watcher that is itself schedule-triggered is subject to every failure mode it exists to detect, and its own silence would be indistinguishable from the silence it is watching for.

Each such workflow SHALL address its own report by an identifier that is a **literal in the workflow file**, distinct per workflow, so that the obligation is a static read of a committed file. That the repository's schedule-triggered workflows each carry such a report SHALL be asserted by the executable suite required by *The Continuous-Integration Configuration Is Itself Verified* in this capability — a scheduled workflow added later without one is a pull request that fails, not a gap discovered by a reader.

The credential that report is sent under SHALL be repository-scoped and SHALL NOT be an Environment secret. Secrets on a stack's Environment are readable only by a job that declares that Environment, and such a job waits on that Environment's protection rules per *Each Stack's Apply Runs Its Own Saved Plan* in this capability — which may or may not require a reviewer, by a repository setting no file here can see. An alarm whose delivery a settings change could make wait for a human's approval is not an alarm.

The report SHALL be emitted from a job that runs whatever the outcome of the rest of the workflow, and that depends on every other job in it. A report emitted only on the success path leaves an early failure to be caught by the observer's silence timeout, which is slower than the failure signal that was available at the time.

A run that is **cancelled** SHALL report neither success nor failure. A cancellation is an operator's act rather than a defect, and reporting it as failure would train the alarm to be ignored; the observer's silence timeout remains the backstop if cancellations continue.

Where these reports are delivered SHALL be configured separately from the destination used by *External Dead-Man's-Switch Heartbeat* (`openspec/specs/iac-platform-services/spec.md`). That destination is deliberately out-of-band — it is the alarm for when the host and everything on it is gone — and routing a weekly continuous-integration failure to it would erode the one alarm that is supposed to be rare and unambiguous.

Because the observer is a third-party service, the configuration that decides when silence becomes an alarm does not live in this repository and SHALL NOT be presented as though it did. The identifier each workflow reports under, the expected period and the tolerated delay SHALL be recorded in the host-bootstrap documentation alongside the secret inventory, and SHALL be referenced from the repository's runbook — one location holding the values and one pointing at it, because two copies of a table nobody re-reads is how the second one comes to disagree with the vendor. This is the same reasoning as the credential-documentation obligation in *Automated Dependency Updates* (`openspec/specs/iac-safety-hardening/spec.md`): a configuration whose only description lives in the change that introduced it becomes undocumented the moment that change is archived.

The tolerated delay SHALL be set against GitHub's **observed** scheduling behaviour rather than the declared cron expression. Scheduled runs in this repository start hours after the minute their `cron:` names — a delay of over four hours has been observed on a nightly schedule — so a tolerance derived from the declared time alarms on a healthy system.

#### Scenario: A scheduled run that fails is reported as a failure
- **WHEN** a schedule-triggered workflow completes with a failed job
- **THEN** it SHALL report that failure to the external observer, without waiting for the observer's silence timeout to expire

#### Scenario: A workflow that stops running at all is detected
- **WHEN** a schedule-triggered workflow does not run at its expected time — because it was disabled after 60 days of repository inactivity, because its trigger was removed, or for any other reason
- **THEN** no report SHALL arrive, and the external observer SHALL raise an alarm once the expected period and its tolerance have elapsed

#### Scenario: A run in which a conditional job is skipped reports success
- **WHEN** a schedule-triggered workflow completes with no job having failed, but with one or more jobs skipped by their own conditions
- **THEN** it SHALL report success, because a skipped job is an ordinary outcome of a healthy run and an alarm that fires when nothing is wrong is an alarm that stops being read

#### Scenario: A failure in an early job is still reported
- **WHEN** a schedule-triggered workflow's first job fails and later jobs are skipped
- **THEN** the reporting job SHALL still run and SHALL report a failure

#### Scenario: A cancelled run raises no alarm of its own
- **WHEN** a scheduled run is cancelled
- **THEN** no failure SHALL be reported for that run

#### Scenario: A scheduled workflow added without a report fails the pull request
- **WHEN** a pull request adds a workflow triggered by `schedule:` that carries no liveness report, or removes the report from one that has it
- **THEN** the required status check SHALL fail on that pull request

#### Scenario: The report needs no human approval
- **WHEN** the reporting job runs
- **THEN** it SHALL read its credential from a repository-scoped secret and SHALL declare no deployment `environment:`, so that it is never queued behind a required-reviewer approval

#### Scenario: The routine alarm does not consume the last-resort one
- **WHEN** the external observer is configured for these reports
- **THEN** their alert destination SHALL be the routine alert destination, and SHALL NOT be the out-of-band destination the platform stack's dead-man's-switch heartbeat alerts to
