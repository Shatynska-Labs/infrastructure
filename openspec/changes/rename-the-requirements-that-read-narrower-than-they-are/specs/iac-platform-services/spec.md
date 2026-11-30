## MODIFIED Requirements

### Requirement: Shared Services Live in a Dedicated Platform Stack
Services common to the whole server (reverse proxy, shared database, and — when added — monitoring) SHALL be defined in a single Compose stack under `platform/`, separate from any per-application Compose file.

#### Scenario: A new application reuses the platform stack
- **WHEN** a new application is deployed to the server
- **THEN** it SHALL reuse the existing platform-managed reverse proxy rather than defining its own
- **AND** for any **non-durable** data it keeps in a relational database on this host, it SHALL reuse the platform-managed database rather than defining a PostgreSQL container of its own
- **AND** any other store it persists on this host is governed by *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`) rather than by this scenario

### Requirement: Single Shared PostgreSQL Instance, Per-Application Databases
The platform stack SHALL run one shared PostgreSQL instance, and the data kept in it SHALL be limited to **non-durable application data**: technical or temporary records whose loss is tolerable to the application that wrote them, or data admitted under the staging rehearsal-data policy below, whose loss is tolerable to the operator. An application that keeps data of that class **in a relational database** on this host SHALL be given its own database within that shared instance rather than running a PostgreSQL container of its own. A non-relational store — a cache, a queue file, an upload directory — is not in scope for this requirement at all, and falls to *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`) instead. An application whose data is **durable** — data whose loss would not be tolerable — SHALL NOT keep it in the shared instance under any circumstances. That is unconditional, and it is what makes this instance classifiable as needing no backup at all. Elsewhere on this host, durable data is governed by *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`), which admits it only where the logical backup and rehearsed restore it requires are already in place. Absent those, durable application data belongs in an external managed service that owns its own backups, and that is the expected answer rather than the exception.

The instance exists so that several small services can share one PostgreSQL rather than each running theirs, and this scoping is what makes the absence of any backup of it a decision rather than an oversight. The corresponding obligation is recorded as *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`), which states what becomes owed if durable data ever does land here.

This requirement binds when an application actually keeps data on this host. An application that keeps none is not in scope for it and is not owed a database.

**An application whose data divides is classified table by table.** Where some of an application's relational data is durable and some is not, only the non-durable part SHALL be placed in its database in the shared instance, and the division SHALL be stated in the change in this repository that records that database. A table the stated division does not name is unclassified, and an unclassified table SHALL NOT be placed in the shared instance. Calling data "business data" or "technical data" does not classify it; the only question is whether its loss would be tolerable to the party this requirement names for it — the application that wrote it, or on a staging host the operator.

**On a staging host, application data in the shared instance is rehearsal data.** The data an application keeps in its database in the shared instance of a host whose environment is staging SHALL be treated as data whose loss is tolerable **to the operator**, who is the only party that writes it, so the whole of that database is non-durable under this requirement regardless of what the same tables hold in production. That holds only while it is true: data copied from production SHALL NOT be placed in a staging host's shared instance, and a staging database that begins holding data whose loss would not be tolerable puts that host in breach of this requirement from that moment. This policy reaches that database and nothing else the application persists on the host.

**Each application's database is its own.** An application's database SHALL be owned by a role of its own, and no other application's role SHALL be able to connect to it. The role and its password are provisioned per host: the same application on two hosts has two independently generated passwords, each delivered only to that host's deploy target, so that one leaked credential reaches one host. No such password SHALL enter a file in this repository.

How a database and its role are provisioned inside the instance, and how its password reaches the application, SHALL be automated, and the trigger for that obligation is the first application given a database in this instance. Until that automation exists, each provisioning is performed by hand by an operator, by the recipe in `docs/onboard-an-application.md`, and this requirement obliges the provisioning rather than any particular mechanism for it.

**This requirement names the document holding that recipe, and that naming SHALL be kept true.** A manual step is performed from the document, so a requirement naming a document that does not hold the recipe sends an operator to the wrong file at the moment they are provisioning a credential by hand. The document named here SHALL hold the recipe, and no other committed Markdown document outside `openspec/` SHALL hold a second copy of it: two copies of a procedure touching a credential drift, and both read as authoritative. The population is bounded that way because the other copies in this repository are deliberate and are not documents an operator would follow — change records under `openspec/` quote the recipe as history, and the test suite carries it as fixtures whose drift from the living recipe is itself a recorded decision.

**One divergence is stated rather than hidden, as of 2026-09-13.** That trigger fired on 2026-09-13, when `commerce-ops` became the first application given a database in this instance, on the staging host. The obligation is due and is not met: that database, its role and its password are provisioned and delivered by hand, and the mechanism and its credential path are owed and not yet built. This requirement SHALL be read as unmet in that one respect, and a manual provisioning SHALL NOT be read as discharging it — for `commerce-ops` or for any application provisioned by hand after it. The mechanism is tracked in `docs/backlog/` as `automate-per-application-database-provisioning`; the obligation is stated here as well, because a backlog entry is deleted when its change is archived. This paragraph is replaced when that mechanism lands, and not before.

#### Scenario: A new application requests a database
- **WHEN** an application deployed to this host needs to store non-durable application data, as this requirement defines it, in a relational database
- **THEN** a database SHALL be provisioned for it within the shared PostgreSQL instance, not a new PostgreSQL container
- **AND** that database SHALL be owned by a role of the application's own, which no other application's role can connect to
- **AND** that role's password SHALL be generated for this host alone, delivered only to this host's deploy target, and SHALL NOT enter a file in this repository

#### Scenario: An application needs durable storage
- **WHEN** an application needs to store data whose loss would not be tolerable
- **THEN** it SHALL use an external managed service that owns its own backups, unless the logical backup and rehearsed restore required by *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`) are already in place
- **AND** it SHALL NOT keep that data in the shared PostgreSQL instance, under any circumstances, whether or not such a backup exists
- **AND** it SHALL NOT keep that data in a PostgreSQL container of its own on this host either, unless the logical backup and rehearsed restore required by *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`) are in place before it lands

#### Scenario: An application's data divides into durable and non-durable parts
- **WHEN** an application is given a database in the shared instance and some of its relational data is durable
- **THEN** the change in this repository that records that database SHALL state which tables are non-durable and which are durable
- **AND** only the tables stated as non-durable SHALL be placed in the shared instance
- **AND** a table the division does not name SHALL NOT be placed there until a change in this repository classifies it

#### Scenario: A staging database holds rehearsal data
- **WHEN** an application is given a database in a staging host's shared instance
- **THEN** that database's whole contents SHALL be treated as data whose loss is tolerable to the operator
- **AND** data copied from a production database SHALL NOT be placed in it
- **AND** that policy SHALL NOT be read to classify any other store the application persists on that host

#### Scenario: The automation trigger has fired and the mechanism is not built
- **WHEN** an application's database in the shared instance has been provisioned, or its password delivered, by hand
- **THEN** this requirement SHALL state, dated, which application fired the trigger and that the mechanism and its credential path are owed
- **AND** that manual provisioning SHALL NOT be read as discharging the obligation to automate it

#### Scenario: The document this requirement names holds the recipe
- **WHEN** this requirement names a committed document as holding the manual provisioning recipe
- **THEN** that document SHALL hold it
- **AND** no other committed Markdown document outside `openspec/` SHALL hold a second copy of it

### Requirement: A Backed-Up Store's Backup Age Is Alerted On
The platform stack SHALL collect, from each application's own metrics directory on the host's data volume, the age of that application's backups, and SHALL alert when a backup is overdue. This is what *No Store on Any Host Holds Data Requiring Backup* (`openspec/specs/iac-safety-hardening/spec.md`) relies on for a store admitted under its fallback: a backup that stops does so silently, and a restore rehearsed once does not recover data the backup never took.

**Collection** SHALL be by node-exporter's textfile collector, reading `*.prom` files from every `/mnt/main/applications/<application>/metrics` directory through node-exporter's existing read-only mount of the host's root filesystem. No monitoring service SHALL be attached to a network an application joins for this purpose, consistent with *Monitoring Services Are Not Reachable From Application Containers*. An application writes its files into its own directory and never reaches a monitoring service.

**The contract an application implements**, one pair of series per kind of backup it takes:

- `backup_last_success_timestamp_seconds{store, kind}` — the Unix time of that kind's last successful backup;
- `backup_max_age_seconds{store, kind}` — the age beyond which that kind is overdue, set by the application from its own recovery targets.

The application SHALL write each file atomically — to a name not ending in `.prom` in the same directory, then renamed — so that the collector never reads a partial file, and SHALL make it readable by others, because the collector does not run as the application's user. Any `# HELP` or `# TYPE` line for a metric name SHALL be byte-identical across every file that emits that name, or omitted, because differing help text is a read error that drops a file's series.

**The collector's pattern SHALL match at least one directory on every host**, an empty one owned by the platform where no application has one, because a pattern matching nothing is itself reported as a read error and would hold the unreadable-file alert permanently firing.

**Alerts**, routed like every other rule:

- a backup whose last success is older than its declared maximum age;
- a last-success timestamp published with no maximum age to judge it by;
- the textfile collector failing to read a file;
- node-exporter failing to gather a series, which is how two files emitting the same series surface — the collector itself serves one, drops the other and reports no read error.

**An expected backup that publishes nothing is not yet alerted on.** That needs the set of stores each host expects, and declaring a store before its first backup would fire from the moment it was declared. Until it is declared, the rule on staleness covers every backup that has succeeded at least once, because its file remains and ages.

#### Scenario: An overdue backup raises an alert
- **WHEN** an application's metrics directory publishes a `backup_last_success_timestamp_seconds` for a `store` and `kind` that is older than the `backup_max_age_seconds` it publishes for the same pair
- **THEN** an alert SHALL fire naming that store and kind

#### Scenario: A timestamp without a maximum age raises an alert
- **WHEN** an application publishes `backup_last_success_timestamp_seconds` for a `store` and `kind` with no `backup_max_age_seconds` for the same pair
- **THEN** an alert SHALL fire naming that store and kind, rather than the backup going unjudged

#### Scenario: An unreadable metrics file raises an alert
- **WHEN** the textfile collector fails to read a file from an application's metrics directory
- **THEN** an alert SHALL fire

#### Scenario: Two files emitting the same series raise an alert
- **WHEN** two files in the application metrics directories emit a series with the same name and labels
- **THEN** an alert SHALL fire, although the textfile collector reports no read error for it

#### Scenario: A host with no application metrics raises nothing
- **WHEN** the platform stack runs on a host where no application has a metrics directory, or none holds a file
- **THEN** none of these alerts SHALL fire

#### Scenario: Collection attaches no monitoring service to the application network
- **WHEN** the committed platform stack definition is read
- **THEN** node-exporter SHALL read the application metrics directories through its read-only root filesystem mount, and SHALL NOT be attached to `platform_edge`

### Requirement: Shared-Stack Service Images Are Pinned to an Exact Release
Every service defined in the shared platform Compose stack SHALL declare its container image by an exact release — an immutable content digest, or the tag its publisher assigns to one release and does not repoint at a later one — and SHALL NOT declare it by a tag the publisher continues to repoint as new releases are published.

The stack is deployed by re-running the deploy pipeline against whatever the tag resolves to at that moment, so a repointed tag makes the version actually running a function of when the last deploy happened rather than of what is committed. Whoever decides that a change reaches production — the merger of its pull request, and the Environment's reviewer where one is required — sees the exact diff before deciding, and a version change that leaves no diff is a change that reaches production without passing that decision.

Which tags float is a property of the publisher, not of the tag's shape. Publishers here differ: most release `MAJOR.MINOR.PATCH`, so a two-component tag of theirs is a series that floats; PostgreSQL's release version has two components, so `postgres:16` floats while `postgres:16.15` is a release. No rule stated over the shape of a tag alone can therefore decide the question for every image, and this requirement SHALL NOT be restated as one that does.

Because the property cannot be read off a committed file, the obligation SHALL be split. An automated check SHALL enforce a **necessary** condition — one no correctly pinned tag can fail — and SHALL record in its own text that this is all it establishes. Whether a tag that passes it also names a release its publisher leaves in place SHALL be established by the human review every change to the stack definition already passes through. A check that presented its necessary condition as the whole obligation would report a floating tag as pinned, which is worse than not checking.

The necessary condition SHALL be a **floor on specificity, never a ceiling**: a tag naming fewer version components than any publisher uses for a release cannot name a release under any publisher's scheme, and is rejected. A ceiling — rejecting tags at or above some component count — would reject correctly pinned releases, `postgres:16.15` among them. What the floor does not catch is a tag specific enough to be a release under one publisher's scheme but a series under its own; that residue is what the human half of the obligation carries, and SHALL be named rather than left implied.

This mirrors the pinning obligation `iac-cicd-pipeline` already places on the container images the Molecule suite executes inside, and applies for the same reason: a dependency resolved at run time is not pinned by the manifest that names it. It does not adopt that requirement's remedy — a digest is admissible here but not mandated, because a stack image is deployed to one host from a diff a human approves, where a legible version tag carries information a digest does not.

#### Scenario: A service declares a tag that names no specific release
- **WHEN** a service in the shared platform Compose stack declares its image by `latest`, by another tag that names a channel rather than a release, or by a tag naming a version series that its publisher repoints at each new release within that series
- **THEN** that declaration SHALL be rejected, and the service SHALL instead name the exact release it is intended to run, or that release's content digest

#### Scenario: The automated check enforces a floor and says so
- **WHEN** the statically decidable part of this obligation is enforced by an automated check
- **THEN** that check SHALL reject `latest`, any other tag naming a channel rather than a version, and any tag naming **fewer than two** version components — two being the fewest any publisher represented here uses for a release, and therefore a floor no correctly pinned tag can fail
- **AND** it SHALL record that passing establishes only a necessary condition — a tag specific enough to pass may still be a series under its own publisher's scheme, and that residue is carried by human review

#### Scenario: The check does not reject a correctly pinned release
- **WHEN** a service names a release using the number of version components its own publisher uses, such as a two-component PostgreSQL release
- **THEN** the check SHALL accept it, because the condition it enforces is a floor on specificity and never a ceiling

#### Scenario: A version change is visible to the deploy approver
- **WHEN** the version of a shared-stack service changes
- **THEN** that change SHALL appear as a committed diff in the stack definition, so whoever decides the change — at the merge, and at the deploy where its Environment requires a reviewer — sees which version they are deciding on
- **AND** this scenario states why the requirement above matters rather than imposing a new obligation: it is already discharged by the pull request's committed diff at the merge, and, where an Environment requires a reviewer, by `iac-platform-deploy-pipeline`'s "Reviewer Sees the Exact Diff Before Approving" requirement, and needs no separate mechanism
