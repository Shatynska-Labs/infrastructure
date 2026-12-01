# `make-molecule-ci-test-every-scenario-on-the-hosts-release`

**Goal**: CI runs every Molecule scenario of every role a run owes, each reported on its own, on the Ubuntu release the hosts run, choosing the roles by one rule that agrees with Ansible's own resolution. Today `molecule test --all` stops at a role's first failing scenario and omits the rest from its recap, every scenario converges Ubuntu 22.04 while the hosts run `resolute`, and the workflow and two Python implementations each decide which roles are this repository's by rules nothing checks against each other or against Ansible.

**Done when**: an `ansible-verify.yml` run whose selection is every role (a `workflow_dispatch`, or a pull request touching `ansible/requirements.yml`) shows one job per role and scenario, each converging an image of the hosts' Ubuntu release; a scenario broken on purpose fails its own job while every other scenario's job still runs and reports `verify` executed; `.github/tests` fails when the workflow's role enumeration, `ansible/scripts/select_molecule_roles.py` or the suite's own rule disagree; and CI fails where any of them disagrees with Ansible's own resolution of a `roles:` entry.

**Steps**:

1. `matrix-the-molecule-suite-over-scenarios-and-bound-each-job` — run Molecule as a matrix over scenarios, each job bounded in time.
2. `run-the-molecule-suite-on-the-hosts-ubuntu-release` — converge every scenario on the Ubuntu release the hosts run.
3. `unify-the-workflows-own-role-discovery` — derive the workflow's role list from the same rule as the two Python implementations, and assert they agree.
4. `bind-the-galaxy-name-resolution-to-ansible-itself` — check both Python resolutions of a `roles:` entry against Ansible's own.

- **Not in scope**: new scenarios for guards Molecule cannot reach (`adopt-the-stubbed-runtime-rig-for-the-guards-molecule-cannot-reach`, `test-a-play-at-play-scope`), and bumping the pinned Galaxy content (`catch-up-the-drifted-galaxy-pins`).
- **Open questions**: none.
- **Opened**: 2026-12-01, by the operator, from a grouping of the backlog.
