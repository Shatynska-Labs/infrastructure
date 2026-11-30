## ADDED Requirements

### Requirement: Unattended Security Updates Run Under a Declared Reboot Policy
Ansible SHALL ensure unattended security updates are installed and enabled on the host rather than relying on the image, and SHALL write their reboot behaviour explicitly. Each environment SHALL declare whether the host reboots itself when an update leaves a reboot pending and, if it does, at what time of day. The declaration has no default: an environment that omits it SHALL fail the converge naming the input, before the role changes the host.

#### Scenario: An environment declaring automatic reboots reboots in its window
- **WHEN** a host whose environment declares automatic reboots at a stated time has converged
- **THEN** the unattended-update configuration SHALL enable automatic reboot when a reboot is pending, at that stated time and at no other

#### Scenario: An environment declaring no automatic reboots never reboots itself
- **WHEN** a host whose environment declares no automatic reboots has converged
- **THEN** the unattended-update configuration SHALL disable automatic reboot explicitly, rather than leaving it to the image's defaults
- **AND** security updates SHALL still be installed unattended

#### Scenario: Updates are enabled whatever the image shipped
- **WHEN** the role converges on a host where unattended updates are not installed, or are installed but not enabled
- **THEN** they SHALL be installed and enabled after the converge

#### Scenario: An absent reboot policy is reported by name
- **WHEN** the role converges with no reboot policy declared for the host's environment
- **THEN** it SHALL fail naming that input, before changing anything on the host, per *A Role's Absent Required Input Is Reported by Name*

#### Scenario: This repository's environments declare their policies
- **WHEN** the committed environment variables are read
- **THEN** staging SHALL declare automatic reboots at a stated nightly time, and production SHALL declare none

### Requirement: Host Units Write Metrics Into One Shared Directory on the Root Disk
The host SHALL carry one fixed directory, on its root filesystem rather than on the platform data volume, into which units defined by this repository's roles write metrics for the platform's textfile collector. Ansible SHALL create it, root-owned and readable by every account, before any role that writes into it. A writer SHALL write each file atomically and readable by others, under the contract *A Backed-Up Store's Backup Age Is Alerted On* states for application metrics.

#### Scenario: The directory exists after a converge
- **WHEN** a host has converged
- **THEN** the shared host-units metrics directory SHALL exist at its fixed path, owned by root and readable and traversable by every account

#### Scenario: The directory does not depend on the data volume
- **WHEN** the platform data volume is not mounted
- **THEN** the host-units metrics directory and the files in it SHALL still be present, because they are on the root filesystem

### Requirement: A Pending Reboot Is Published as a Host Metric
The host SHALL publish, in the host-units metrics directory, whether a reboot is pending and, while one is, when it was first observed since the last boot. It SHALL be written at every boot, whenever the pending-reboot marker is created or rewritten, and by every converge. Its writer is event-triggered, not a scheduled unit under *Scheduled Host Units Report Their Own Liveness*; a writer that stops is caught by the platform's alerting.

#### Scenario: A reboot becoming pending is published
- **WHEN** an update creates the system's pending-reboot marker on a running host
- **THEN** the published metric SHALL state that a reboot is pending, with the time it was first observed, without waiting for a converge or a timer

#### Scenario: The first observation is kept while the reboot stays pending
- **WHEN** a second update rewrites the pending-reboot marker before the host has rebooted
- **THEN** the published time first observed SHALL be unchanged, so the age of a pending reboot is not reset by further updates

#### Scenario: A reboot clears it
- **WHEN** the host reboots
- **THEN** after boot the published metric SHALL state that no reboot is pending, and SHALL have been written since that boot

#### Scenario: A converge on a host already pending publishes it
- **WHEN** the role first converges on a host that already carries the pending-reboot marker
- **THEN** after the converge the published metric SHALL state that a reboot is pending

#### Scenario: A converge corrects a metric the event trigger missed
- **WHEN** the role converges on a host whose published metric states no reboot is pending while the pending-reboot marker is present
- **THEN** after the converge the published metric SHALL state that a reboot is pending

#### Scenario: A converge that changes nothing reports no change
- **WHEN** the role converges on a host whose published metric already matches the marker's state and was written since the host last booted
- **THEN** the converge SHALL report no change for the metric, so the role stays idempotent

#### Scenario: A converge rewrites a metric not written since the last boot
- **WHEN** the role converges on a host whose published metric matches the marker's state but was last written before the host last booted
- **THEN** the converge SHALL rewrite it and report a change, so a boot write that did not happen is corrected
