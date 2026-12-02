# `deliver-platform-secrets-intact-and-rotate-them-cleanly`

**Goal**: a secret the platform deploy delivers reaches every service that uses it with its value unchanged, whatever characters it holds, and a rotation of it takes effect everywhere that value was accepted, including Postgres roles and open login sessions, with the deploy failing rather than reporting success when what runs is not what shipped. Today a value survives only the dotenv parser it was measured against, is interpolated unescaped into YAML and command arguments, and a rotation can report success while Postgres and Grafana sessions go on accepting the old value.

**Done when**: on `main-staging`, three things are observed. First, each secret `platform-deploy.yml` renders, set for the test to one containing `#`, `:`, `"`, `$`, `\` and a space, is read back byte-identical (compared as digests) where its consumer reads it: Traefik's resolved `command:`, the `api_url` and `url` parsed from the configuration file inside the Alertmanager container (its `/api/v2/status` redacts them) and each credential's container environment. Second, the Postgres superuser password, the exporter password and the Grafana admin password, each rotated to such a value, are accepted with the new value and refused with the old one, `pg_up` reads `1` after the exporter's rotation, and a Grafana session opened before the rotation gets `401` on `/api/user`. Third, a deploy run with one changed service held back from replacement fails and names that service's hash mismatch. Every step is done as well.

**Steps**:

1. `escape-a-value-for-the-configuration-it-is-interpolated-into` — escape a value for the YAML or command argument it is interpolated into, not only for the dotenv parser.
2. `read-the-rendered-env-back-through-the-host-s-own-parser` — check on the host that the rendered `.env` parses back to the values that were written.
3. `assert-no-secret-is-built-into-a-url` — statically refuse a secret interpolated into a URL.
4. `reconcile-the-credentials-postgres-stores-once` — make a rotated Postgres credential replace the one Postgres stored at `initdb` or by hand.
5. `revoke-grafana-sessions-on-a-password-rotation` — end sessions opened under the previous Grafana admin password.
6. `verify-at-deploy-time-that-what-shipped-is-what-runs` — fail a deploy whose running containers' configuration hash differs from what it shipped.

- **Not in scope**: application secrets held in each application's own repository, and Ansible Vault values the host converge renders.
- **Open questions**: whether every rotation of the Grafana admin password ends open sessions, as Done when assumes, or only a deliberate one, which `revoke-grafana-sessions-on-a-password-rotation` leaves open.
- **Opened**: 2026-12-01, by the operator, from a grouping of the backlog.
