## MODIFIED Requirements

### Requirement: Metrics Dashboards Are Available
The platform stack SHALL provide a dashboard interface over the collected metrics, so host and per-service health can be inspected visually, not only through raw alert notifications. The dashboard interface SHALL be reachable only over the host's private tailnet, not through the platform's public-facing reverse proxy, and SHALL require a non-default credential to access.

Where the dashboard interface generates an absolute URL of its own — a redirect, a link embedded in a notification, or a link shared between operators — that URL SHALL address the host at the same private-tailnet address the interface is published on, not an address that resolves to whatever machine happens to open it.

**The credential the dashboard interface accepts SHALL be the one the most recent deploy delivered**, whenever the interface is running, and not the one it was first created with. The interface's own stored state outlives its container, so delivering a new credential to the container is not by itself sufficient. A previous credential SHALL be rejected once a deploy delivering a new one has completed. Where the credential the deploy delivered cannot be made the accepted one, the interface SHALL NOT become ready, so that the deploy fails rather than reporting success with the previous credential still accepted. The delivered secret is therefore the only source of that credential: one changed through the interface itself is replaced on the interface's next start. Making the delivered credential the accepted one SHALL NOT place it in any process's arguments or in the service definition. Login sessions established before a rotation are not within this requirement.

#### Scenario: An operator views current health
- **WHEN** an operator on the tailnet opens the dashboard interface
- **THEN** they SHALL be able to view host resource usage, per-container health, and per-application HTTP error rates

#### Scenario: The dashboard interface is not reachable from the public internet
- **WHEN** a request for the dashboard interface arrives on the platform's public-facing reverse proxy or any other public interface
- **THEN** it SHALL NOT be served, because the dashboard interface is bound only to the host's private tailnet interface

#### Scenario: The dashboard interface has no default credential
- **WHEN** the monitoring stack is deployed
- **THEN** the dashboard interface's administrative credential SHALL be set from a secret sourced outside the repository, not left at its default value

#### Scenario: A generated link addresses the host, not the viewer's own machine
- **WHEN** the dashboard interface is asked for the absolute base URL it builds its own links and redirects from
- **THEN** that URL SHALL address the host at the private-tailnet address the interface is published on, so that following such a link from any tailnet peer reaches the dashboard rather than that peer's own loopback interface

#### Scenario: The configured base URL is not a literal that ignores where the interface is published
- **WHEN** the shared platform stack's definition is read
- **THEN** the dashboard interface's configured base URL SHALL be derived from the same value that determines the address it is published on, rather than being a literal address — including `localhost` — that is correct only on the host itself

#### Scenario: A rotated dashboard credential replaces the previous one
- **WHEN** the dashboard credential secret is changed and the stack is deployed, the interface's stored state having been created with the previous value
- **THEN** once the deploy completes, the interface SHALL accept the new credential and SHALL reject the previous one

#### Scenario: A first start accepts the delivered credential
- **WHEN** the interface starts for the first time, with no stored state
- **THEN** it SHALL accept the delivered credential and SHALL reject its default one

#### Scenario: A credential that cannot be applied fails the deploy
- **WHEN** the delivered credential cannot be made the one the interface accepts
- **THEN** the interface SHALL NOT become healthy, so that the deploy's wait for health fails
