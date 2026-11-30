## ADDED Requirements

### Requirement: A Pending Host Reboot Is Alerted On
The platform stack SHALL collect the host-units metrics directory through node-exporter's textfile collector and existing read-only root filesystem mount, alongside the application metrics directories. It SHALL alert when a reboot has been pending for longer than 30 hours, which is longer than an automatic nightly reboot leaves one pending. It SHALL also alert when the pending-reboot metric is absent, or was last written before the host's last boot.

#### Scenario: A reboot pending too long raises an alert
- **WHEN** the host publishes a pending reboot first observed more than 30 hours ago
- **THEN** an alert SHALL fire through that host's own stack's alert channel, which identifies the host, and SHALL point to the operator reboot procedure

#### Scenario: A reboot pending briefly raises nothing
- **WHEN** a reboot has been pending for less than 30 hours
- **THEN** the pending-reboot alert SHALL NOT fire

#### Scenario: A missing pending-reboot metric raises an alert
- **WHEN** the collector serves no pending-reboot metric for the host for a sustained period
- **THEN** an alert SHALL fire stating that pending reboots are not being observed, rather than the absence reading as no reboot pending

#### Scenario: A metric not written since the last boot raises an alert
- **WHEN** the file carrying the pending-reboot metric was last modified before the host's last boot, for a sustained period
- **THEN** an alert SHALL fire stating that the writer did not run at boot

#### Scenario: Collection attaches no monitoring service to the application network
- **WHEN** the committed platform stack definition is read
- **THEN** node-exporter SHALL read the host-units metrics directory through its read-only root filesystem mount, with no new mount and no new network
