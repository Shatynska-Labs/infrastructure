## MODIFIED Requirements

### Requirement: A Shipped Configuration Change Is Visible to the Container Runtime
The shared platform stack embeds its monitoring, alerting and dashboard configuration inside the stack definition itself rather than in separate files — a choice made to keep the deploy-receive script's fixed two-member extraction list narrow, recorded with its reason at that list in `ansible/roles/deploy_user/tasks/main.yml` — and the runtime copies that configuration into each container when the container is created. A service's embedded configuration therefore changes only when its container is replaced.

Where the runtime decides whether to replace a container by comparing a digest of the service definition, and that digest does not cover embedded configuration content, the stack definition SHALL carry — for each service that mounts embedded configuration — a property the digest does cover, whose value changes whenever that service's own embedded configuration changes and does not change when any other service's does.

Satisfying this by replacing every service on every deploy SHALL NOT be used, because it would replace stateful services whose configuration did not change.

"Embedded configuration" in the paragraphs above means the configuration **as committed**. A value inside it that is interpolated at deploy time from outside the repository — a secret rendered into the deploy environment — moves no committed text when it is rotated, so no property derived from the committed text can move. **Such values SHALL be covered separately.** For each service whose embedded configuration interpolates a value from outside the repository, the service definition SHALL carry a property the runtime's digest covers, computed by the deploy job at deploy time from exactly the values that service's embedded configuration interpolates, which changes whenever any of those values changes and does not change when none of them does, nor when a value only another service interpolates changes. A rotated value therefore replaces the service that interpolates it, and only that service.

That property SHALL NOT carry any of the values it is computed from, nor any form of them from which a value could practically be recovered, and the deploy job SHALL NOT print it.

**What this requirement establishes, and what it does not.** It makes a change to the committed configuration, and a change to a value that configuration interpolates, visible to the comparison that decides replacement. It does NOT establish that a deploy reporting success has applied everything it shipped: a container can fail to be replaced for reasons no property of the definition can express, and nothing here compares a running container against the definition after the deploy. That confirmation is a strictly wider guarantee, it is not implied by this requirement, and it is not to be read as discharged by it.

#### Scenario: A configuration-only change reaches the running service
- **WHEN** a deploy ships a change confined to a service's embedded configuration and to the property this requirement obliges, with no change to that service's image or runtime properties
- **THEN** that service's definition SHALL differ from the one its running container carries, so that the runtime replaces the container rather than leaving it in place

#### Scenario: Only the service whose configuration changed is replaced
- **WHEN** a deploy ships a change to one service's embedded configuration
- **THEN** every other service SHALL be left in place, including other services that also mount embedded configuration, because each service's property is a function of its own configuration alone

#### Scenario: A stale marker fails before it reaches a deploy
- **WHEN** embedded configuration is edited and the property this requirement obliges is maintained in the stack definition rather than computed at deploy time, and that property is not updated to match
- **THEN** that discrepancy SHALL fail a check that blocks the pull request, rather than being discovered as a deploy that reports success and changes nothing

#### Scenario: A rotated value interpolated into embedded configuration reaches the running service
- **WHEN** a deploy renders a new value for a secret that a service's embedded configuration interpolates, with no committed change
- **THEN** that service's definition SHALL differ from the one its running container carries, so that the runtime replaces the container and the new value reaches it

#### Scenario: A deploy rotating no interpolated value replaces nothing on that account
- **WHEN** a deploy renders the same values as the previous deploy, with no committed change
- **THEN** no service's deploy-time property SHALL differ from the one its running container carries

#### Scenario: Every interpolated value is covered
- **WHEN** the stack definition and the deploy workflow's committed text are read
- **THEN** every service whose mounted embedded configuration interpolates a value SHALL carry the deploy-time property, the deploy job SHALL compute it from exactly the names that service's configuration interpolates, and no service whose configuration interpolates nothing SHALL carry it

#### Scenario: The deploy-time property discloses no value
- **WHEN** the deploy workflow's committed text is read
- **THEN** the property SHALL be written through the single escaping point *Platform Secrets Rendered from CI at Deploy Time* requires, computed by a one-way digest of the values, and no line SHALL print it
