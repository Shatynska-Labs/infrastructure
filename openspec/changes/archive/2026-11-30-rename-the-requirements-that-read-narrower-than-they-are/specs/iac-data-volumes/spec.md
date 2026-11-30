## REMOVED Requirements

### Requirement: Conditional Prod Volume Creation

**Reason**: Renamed. The name said production while the requirement already governed both stacks' volumes and how they differ.

**Migration**: Replaced in full by *Conditional Volume Creation* below. Every obligation and every scenario title is carried across. Widened: the toggle is required of every stack that declares a volume, and the two scenarios that held of any stack say so. The citation of *No Store on This Host Holds Data Requiring Backup* names its replacement.

## ADDED Requirements

### Requirement: Conditional Volume Creation
Every stack that declares a volume SHALL expose a boolean variable that controls whether its volume module creates any resources, independent of the rest of the volume's configuration (size, name). `main-production` and `main-staging` each do.

**The `main-production` volume's existence SHALL depend on the volume-enabled variable alone, not on the server's own toggle.** The volume declares a location of its own (see Requirement: Volume Attached to Prod Server at Creation), so it can exist while no server does. With the server disabled the volume SHALL be kept, detached, and with the server re-enabled it SHALL be attached to the new server. This is required because `main-production`'s volume holds a store admitted under *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`), and a volume destroyed by the toggle would discard the data that store's backups exist to recover, on an act meant only to stop a server.

**`main-staging`'s volume remains coupled to its server**, its effective existence depending on both toggles together, because it holds no store needing a backup and its server toggle exists to stop paying for staging without deleting its configuration. A stack whose volume comes to hold such a store SHALL be decoupled in the same change that admits it.

Configuration values SHALL remain declared in the stack's variables and non-secret tfvars regardless of either toggle's current value, so re-enabling the volume requires changing only the toggle(s), not restoring deleted configuration.

**The volume's name SHALL NOT carry the role of the server it is attached to.** A volume is project-local, so it is distinguished from a second volume in the same stack by rank rather than by what uses it; a name describing the consumer is one that becomes wrong when a second consumer appears, and a name is not what any consumer resolves. The on-host mount path is derived from the volume's **id** (`/dev/disk/by-id/scsi-0HC_Volume_<id>`), not from its name, so renaming the volume SHALL NOT disturb an existing mount.

#### Scenario: Toggle enabled creates the volume
- **WHEN** a stack's volume-enabled variable is `true` and its server is also enabled
- **THEN** `terraform plan` SHALL show the `main` volume and its configuration exactly as declared, attached to that server

#### Scenario: Volume toggle disabled creates nothing
- **WHEN** a stack's volume-enabled variable is `false`
- **THEN** `terraform plan` SHALL show no volume resource, and any previously-created volume SHALL be planned for destruction

#### Scenario: Disabling the server keeps the production volume
- **WHEN** the `main-production` stack's server toggle is `false` and its volume-enabled variable is `true`
- **THEN** `terraform plan` SHALL NOT plan the volume's destruction or replacement, and the volume SHALL carry no server reference in configuration

#### Scenario: Disabling the server also removes the volume
- **WHEN** the `main-staging` stack's server toggle is `false`, regardless of its volume-enabled variable's value — staging only, its volume being coupled to its server
- **THEN** `terraform plan` SHALL show no volume resource for that stack, and any previously-created volume SHALL be planned for destruction

#### Scenario: Re-enabling requires no lost configuration
- **WHEN** the volume-enabled variable and the server's own toggle are both changed back to `true`
- **THEN** the volume SHALL be planned for creation, or, where it was kept, for attachment to the new server, using the same size and name already present in the stack, with no additional values needing to be reconstructed
