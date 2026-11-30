## ADDED Requirements

### Requirement: Shared-Stack Services Declare a Memory Limit
Every service in the shared platform Compose stack SHALL declare a memory limit and SHALL be denied swap beyond it, so that no one platform service can take the host's memory from every other container on it, and a service reaching its limit has a process killed instead of moving its excess into the host's shared swap. This requirement does not require a CPU limit, and does not govern an application's own containers.

#### Scenario: Every shared-stack service declares a bounded memory limit
- **WHEN** the shared platform Compose stack's definition is read
- **THEN** every service in it SHALL declare a memory limit, and SHALL declare no swap allowance beyond that limit

#### Scenario: A platform service exceeding its limit does not starve the host
- **WHEN** a platform service's memory use grows past its declared limit
- **THEN** the kernel SHALL kill a process within that service rather than within any other container, and the memory available to every other container on the host SHALL NOT be consumed by it
- **AND** where the process killed is the service's main process, the service SHALL be restarted under its restart policy

#### Scenario: A newly added shared-stack service declares a memory limit
- **WHEN** a new service is added to the shared platform Compose stack
- **THEN** its definition SHALL include a memory limit and no swap allowance beyond it, and not be left unbounded

### Requirement: Shared-Stack Memory Limits Are Sized From Observation
Each shared-stack service's memory limit SHALL be derived from that service's observed memory working set on the hosts running the stack, or, where its memory need is fixed by its own configuration rather than shown by its usage, from that configuration; never guessed. The figures a limit was derived from SHALL be recorded where it is declared, so a later resizing starts from evidence.

#### Scenario: A limit's evidence is recorded beside it
- **WHEN** a shared-stack service's memory limit is read in the Compose stack's definition
- **THEN** the observed peak or the configuration it was derived from, and when that was read, SHALL be recorded beside it

## MODIFIED Requirements

### Requirement: Metrics-Based Alerting Covers Host and Service Health
The platform stack SHALL evaluate alert rules covering, at minimum: per-application HTTP error rate, container crash-looping or repeated restarts, container out-of-memory kills, a container approaching its memory limit, and host resource pressure (disk, CPU, memory). An alert SHALL be based on collected metrics, not on parsing container log content.

An alert rule whose subject is a container SHALL select only series that identify one. The container metrics the platform stack collects are reported per control group, and a host runs many control groups that are not containers — system services, login sessions, and whatever else the init system supervises — whose ordinary starting and stopping is not an event this alerting exists to report. A rule that does not exclude them reports their churn as a container incident, and does so in a notification that can name no container, because those series carry no container name to put in it.

A container approaching its memory limit is one whose memory working set stays above a configured fraction of the memory limit it declares, for a sustained period. A container that declares no memory limit has none to approach, and SHALL NOT raise this alert, however much memory it uses; host memory pressure is what covers it.

#### Scenario: Sustained per-application error rate triggers an alert
- **WHEN** an application's HTTP 5xx rate, as observed via Traefik's metrics, exceeds a configured threshold for a sustained period
- **THEN** an alert SHALL fire identifying that application

#### Scenario: A crash-looping container triggers an alert
- **WHEN** any container on the host restarts repeatedly within a short window, or is OOM-killed
- **THEN** an alert SHALL fire identifying that container by name

#### Scenario: A container approaching its memory limit triggers an alert
- **WHEN** any container on the host that declares a memory limit, whether a platform service or an application's container, holds its memory working set above the configured fraction of that limit for a sustained period
- **THEN** an alert SHALL fire identifying that container by name, before the limit is reached and the container is killed

#### Scenario: A container with no memory limit raises no near-limit alert
- **WHEN** a container that declares no memory limit uses any amount of memory
- **THEN** the near-limit alert SHALL NOT fire for it

#### Scenario: A control group that is not a container raises no container alert
- **WHEN** a control group on the host that is not a container — a system service restarted by an unattended upgrade, or a login session's control group created and destroyed by repeated short-lived logins — starts repeatedly within the same window that would raise the crash-looping alert for a container
- **THEN** no container alert SHALL fire for it, because the rule's subject is restricted to series that identify a container
- **AND** an out-of-memory kill inside such a control group SHALL likewise raise no container alert, the restriction applying to every series the rule reads rather than only to the one that reports starts

#### Scenario: Host resource pressure triggers an alert
- **WHEN** host disk usage, CPU usage, or memory usage exceeds a configured threshold for a sustained period
- **THEN** an alert SHALL fire identifying the affected resource

#### Scenario: A metrics source becoming unreachable triggers an alert
- **WHEN** a metrics source the platform stack scrapes (for example postgres-exporter) becomes unreachable for a sustained period
- **THEN** an alert SHALL fire identifying that it can no longer be scraped, rather than that metrics gap going unnoticed
