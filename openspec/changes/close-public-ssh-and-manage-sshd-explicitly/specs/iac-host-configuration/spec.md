## MODIFIED Requirements

### Requirement: Host Joins a Private Tailnet for Non-Operator SSH Access
Ansible SHALL join every host this repository configures to a private tailnet (Tailscale), and SHALL permit SSH (22) on that tailnet's interface. The tailnet is how every caller reaches a configured host over SSH — the operator, the converge workflow, and the deploy jobs in `iac-platform-deploy-pipeline` — so that none of them depends on SSH being reachable from the public internet.

Permitting SSH on the tailnet interface SHALL be unconditional: it SHALL NOT depend on `hardening_ssh_allowed_cidrs`, so that a host whose public SSH sources are empty remains reachable.

This requirement does not change, and SHALL NOT be used to justify changing, the prohibition on `ssh_allowed_cidrs`/`hardening_ssh_allowed_cidrs` containing `0.0.0.0/0`.

#### Scenario: Host is reachable over the tailnet
- **WHEN** the host-baseline playbook runs with a valid Tailscale auth key supplied
- **THEN** the host SHALL join the configured tailnet and SHALL accept SSH connections arriving on the tailnet interface

#### Scenario: Public-interface SSH restriction is unaffected
- **WHEN** the tailnet is configured
- **THEN** SSH on the public interface SHALL be admitted from exactly the sources in `hardening_ssh_allowed_cidrs` and no others — none when that list is empty — and the tailnet SHALL NOT be the reason any public-interface rule is added

#### Scenario: Tailnet SSH does not depend on public SSH sources
- **WHEN** a host is converged with `hardening_ssh_allowed_cidrs` empty
- **THEN** UFW SHALL still admit SSH (22) from the tailnet range, and no rule permitting SSH from `0.0.0.0/0` on any interface SHALL be introduced

#### Scenario: Tailscale auth key is never committed
- **WHEN** the host's Tailscale auth key is generated or rotated
- **THEN** it SHALL be stored outside version control (Ansible Vault or a run-time variable) and SHALL NOT appear in plaintext anywhere in the repository

### Requirement: The Address a Converge Connects To Is Selected Per Run
The address a host-configuration run connects to SHALL be selected per run, and SHALL default to the address an operator's first converge of a host can reach.

Two callers need different addresses and neither is wrong. An operator converging a host for the first time must reach it on its public address, because joining the private tailnet is something that run has not done yet, and SSH is open on the public address only while that stack's bootstrap has widened it (*Public SSH Is Closed Outside a Host's Bootstrap*). Every other run must reach the host over the tailnet, because outside a bootstrap the cloud firewall admits SSH from nowhere — and widening it to the address range of a continuous-integration provider would replace a boundary with a formality.

The default SHALL be the public address, so that a run supplying nothing behaves as a first converge requires and the bootstrap path stays reachable. Selecting the tailnet address SHALL be a deliberate act of the run that wants it.

The selection SHALL decide only which address is dialled. It SHALL NOT relax any other guard: the environment the run names, the refusal when that environment's group holds no host, and each role's own required-input assertions apply identically under either address.

A selection the inventory cannot honour SHALL fail the run rather than falling back to another address. A run that silently reached a host by a route its operator did not choose is worse than one that did not connect.

#### Scenario: A run supplying no selection reaches the public address
- **WHEN** a host-configuration run is started without selecting a connection address
- **THEN** it SHALL connect to the host's public address, as a first converge of a host not yet on the tailnet requires

#### Scenario: A run selecting the tailnet address reaches the host over the tailnet
- **WHEN** a host-configuration run selects the tailnet address, from a machine that is a member of that tailnet
- **THEN** it SHALL connect to the host over the tailnet, without any allowance for that machine in the cloud firewall

#### Scenario: An unrecognised selection fails the run
- **WHEN** a host-configuration run selects a connection address the inventory cannot resolve or does not recognise
- **THEN** the run SHALL fail, rather than falling back to another address

#### Scenario: The selection adds no reachable host and removes no guard
- **WHEN** a run selects either address
- **THEN** the set of hosts it configures SHALL be the environment's group exactly as before, and every refusal that applied to the run SHALL still apply

## ADDED Requirements

### Requirement: Public SSH Is Closed Outside a Host's Bootstrap
Each stack's committed public SSH sources SHALL be empty — `ssh_allowed_cidrs` in its `terraform.tfvars` and `hardening_ssh_allowed_cidrs` in its environment's `group_vars` — so that neither the cloud firewall nor UFW admits SSH from the public internet.

The one exception is a host's bootstrap: the first converge of a new or rebuilt host, which joins the tailnet and therefore cannot travel over it. For that, the stack's `ssh_allowed_cidrs` SHALL be widened to the operator's range by a pull request applied through the pipeline, the workstation converge SHALL supply the same range to `hardening` as a run-time variable rather than by editing the environment-wide `group_vars`, and once the converge has been handed to the pipeline a further pull request SHALL return `ssh_allowed_cidrs` to empty. Both pull requests and their order SHALL be documented in `docs/bootstrap-a-new-host.md` and `docs/runbook-rebuild.md`, together with recovery when the tailnet is unreachable.

UFW's public SSH rules SHALL be reconciled to `hardening_ssh_allowed_cidrs` on every converge: a rule admitting SSH (22/tcp) from a source that is neither in that list nor the tailnet range SHALL be removed, so that emptying the list closes the host firewall and a bootstrap's run-time range does not outlive the next converge that omits it.

#### Scenario: The environment-wide UFW list is never widened
- **WHEN** any environment's `group_vars` is read
- **THEN** its `hardening_ssh_allowed_cidrs` SHALL be empty, a bootstrap's range being supplied at run time instead

#### Scenario: A bootstrap's closing pull request empties the cloud firewall list
- **WHEN** a bootstrap's closing pull request has merged
- **THEN** that stack's `ssh_allowed_cidrs` SHALL be empty; this is enforced by the documented procedure, not by a static check, because a widened list on the trunk during a bootstrap is correct and indistinguishable in a committed file from one left open

#### Scenario: A non-canonical source is refused before the host changes
- **WHEN** `hardening_ssh_allowed_cidrs` holds an entry that is not a network in canonical form (for example one with host bits set)
- **THEN** the run SHALL fail, naming the entry, before any task changes the host

#### Scenario: A stale public SSH rule is removed by a converge
- **WHEN** a host's UFW admits SSH from a source not in `hardening_ssh_allowed_cidrs` and not the tailnet range, and the host is converged
- **THEN** that rule SHALL be absent afterwards, the tailnet SSH rule SHALL be present, and every rule for a source in the list SHALL be present

#### Scenario: A bootstrap converge admits the operator's range for that run
- **WHEN** a first converge is run from the operator's workstation with the operator's range supplied as `hardening_ssh_allowed_cidrs` at run time
- **THEN** UFW SHALL admit SSH from that range for the duration of that converge, so the run is not cut off when UFW is enabled

#### Scenario: The next pipeline converge closes the bootstrap's rule
- **WHEN** a host bootstrapped with a run-time range is next converged with the committed, empty list
- **THEN** the UFW rule for that range SHALL be removed

### Requirement: The SSH Daemon's Authentication Settings Are Managed Explicitly
Ansible SHALL configure `sshd` on every host it configures, rather than relying on the image's defaults, so that key-only authentication holds whatever the image ships. The effective configuration SHALL be: `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitEmptyPasswords no`, and `PermitRootLogin prohibit-password`.

The settings SHALL be written to a drop-in that takes precedence over any other drop-in the image ships, SHALL be validated by `sshd` before they are installed, and SHALL be applied by reloading `sshd` only when they change. The converge SHALL then read `sshd`'s **effective** configuration and fail if any of the four values differs, because a drop-in that `sshd` never reads — no `Include`, or an earlier file setting the same keyword — would otherwise pass while changing nothing.

#### Scenario: The effective configuration is key-only
- **WHEN** a host has been converged
- **THEN** `sshd -T` SHALL report `passwordauthentication no`, `kbdinteractiveauthentication no`, `permitemptypasswords no` and `permitrootlogin prohibit-password` — or `permitrootlogin without-password`, the name an older OpenSSH prints for the same value

#### Scenario: An image default allowing passwords is overridden
- **WHEN** another drop-in on the host sets `PasswordAuthentication yes`
- **THEN** after a converge `sshd -T` SHALL still report `passwordauthentication no`

#### Scenario: An inert drop-in fails the converge
- **WHEN** the managed drop-in is installed but `sshd`'s effective configuration does not carry one of the four values
- **THEN** the converge SHALL fail, naming the setting, rather than reporting success

#### Scenario: The drop-in is validated before it is installed
- **WHEN** the task installing the managed drop-in is read
- **THEN** it SHALL carry `sshd`'s own validation of the rendered file, so that a file `sshd` rejects is never installed; this is a structural property checked statically, since the settings are fixed and no input can render them invalid

#### Scenario: The running daemon carries the asserted configuration
- **WHEN** the drop-in changes during a converge
- **THEN** `sshd` SHALL be reloaded before the effective configuration is asserted, so that a later failing task cannot leave the reload pending and lost

#### Scenario: A second converge changes nothing
- **WHEN** a host already carrying the managed drop-in is converged again
- **THEN** the drop-in task SHALL report no change and `sshd` SHALL NOT be reloaded
