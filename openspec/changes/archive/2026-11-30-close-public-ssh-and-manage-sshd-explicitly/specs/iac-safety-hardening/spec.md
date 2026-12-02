## MODIFIED Requirements

### Requirement: Default-Deny Network Baseline
Every server managed by this repository SHALL have an `hcloud_firewall` attached, configured default-deny for inbound traffic, with allowed inbound rules enumerated explicitly including their source CIDRs.

The module SHALL make firewall attachment structural rather than optional, so that a server without a firewall is not expressible through it.

An empty list of SSH source CIDRs SHALL be accepted and SHALL produce no inbound SSH rule, rather than being refused as a lockout: hosts are reached over a private tailnet that the cloud firewall does not gate, and closing public SSH is a supported posture.

#### Scenario: Prod server is not reachable on unspecified ports
- **WHEN** the prod server is created and a connection is attempted to an inbound port not explicitly allowed by its firewall rules
- **THEN** the connection SHALL be refused by the firewall

#### Scenario: SSH exposure is explicitly scoped
- **WHEN** the firewall permits inbound SSH
- **THEN** it SHALL do so only from explicitly enumerated source CIDRs, and SHALL NOT permit SSH from `0.0.0.0/0`

#### Scenario: No SSH sources produce no SSH rule
- **WHEN** the server module is given an empty list of SSH source CIDRs
- **THEN** the plan SHALL succeed, and the firewall SHALL carry no inbound rule for port 22
