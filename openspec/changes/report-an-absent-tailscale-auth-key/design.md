## Context

The `tailscale` role installs Tailscale, starts `tailscaled`, reads `tailscale status --json` into `tailscale_status_check`, and runs *Bring the host onto the tailnet* (`tailscale up --authkey={{ tailscale_auth_key }} …`, `no_log: true`) under a four-limb `when:` whose order is load-bearing and whose `POLARITY` comment fixes that an absent, empty or unparseable status means **not connected**. `tailscale_auth_key` has no default and nothing else reads it.

Two callers supply it. An operator converging a new host by hand passes `-e tailscale_auth_key=…` (`docs/bootstrap-a-new-host.md` §6.3, `docs/runbook-rebuild.md`). `.github/workflows/host-converge.yml` passes `tailscale_auth_key=''` on every converge: it reaches hosts only over the tailnet, so every host it can open a session to is already joined.

Measured on 2026-11-30 against the image every scenario in this repository pins (`geerlingguy/docker-ubuntu2204-ansible@sha256:0172e3b5…`), privileged with systemd as PID 1: `tailscale=1.104.2` installs from the same apt source the role adds, `tailscaled` is `active`, and `tailscale status --json` exits 0 with `"BackendState": "NeedsLogin"`. So a container satisfies the join condition through its fourth limb, without any stub.

## Goals / Non-Goals

**Goals:**

- A run that will attempt the join without a usable key fails with a message naming `tailscale_auth_key` and how to supply it, instead of the `censored` result.
- A run that will not attempt the join never reads the key, so re-converges and every pipeline converge are unchanged.
- The condition that decides both is written once.
- The role gets Molecule scenarios that observe the failure path.

**Non-Goals:**

- Validating the key's form (`tskey-auth-` prefix) or that Tailscale will accept it. A rejected key still fails at the censored join, and §6.3a remains the procedure for it.
- Moving the diagnostic ahead of the role's host-changing tasks. See Decision 3.
- A scenario for a host already on the tailnet. No container can be one without a real tailnet and a real key; Decision 4 covers that half statically.
- Changing `host-converge.yml`'s behaviour. It keeps passing `''`.

## Decisions

### 1. Compute the join condition once into a fact; gate both tasks on it

A `set_fact` immediately after *Check current tailnet connection status* sets `tailscale_join_required` to the existing four-limb expression, moved verbatim with its ordering and `POLARITY` comments. The new assert and *Bring the host onto the tailnet* each carry `when: tailscale_join_required` and nothing else.

The backlog entry's hazard is that a second copy of the condition can drift from the first, and reading `POLARITY` wrong silently stops a host joining. One expression, referenced twice, removes the second copy rather than guarding it.

The `set_fact` runs in check mode as the status read does (`set_fact` is not skipped under `--check`), so `host-baseline.yml --check` evaluates the condition as it does today.

*Alternatives considered.* Duplicating the expression on the assert — rejected, it is the drift the entry warns about. A `block:` holding the assert and the join under one `when:` — rejected: a block's `when:` is inherited by each task and re-evaluated per task, which is the same condition stated once, but it moves the join into a block for no other reason and makes the static check in Decision 4 read structure rather than a name.

### 2. "Not supplied" is undefined, non-string, or blank — and it is only asked when the join will run

The assert, under `tailscale_join_required`, requires `tailscale_auth_key is defined`, `is string`, and `| trim | length > 0`. Empty is not given a meaning by this role: `tailscale up --authkey=` cannot join a host.

This is safe for the pipeline because the pipeline's `''` meets the assert only where the join condition holds, and the pipeline reaches a host only over the tailnet, where the condition does not hold. The one residual path `host-converge.yml` already names — a host on the tailnet whose status read is unparseable — now fails at the named diagnostic instead of the censored join. On an applying converge that is an improvement on the same loud failure, and the message says so (Decision 3). Under `--check` it is not the same: the join is a `command` task, skipped in check mode, so that path used to pass a check run and now fails it at the assert. Accepted: a host whose `tailscaled` cannot be read is one an applying converge would already fail on, and the check run now says so first.

*Alternatives considered.* Firing on undefined only — rejected: an operator's `-e tailscale_auth_key=` with an unset shell variable produces `''`, which is the likeliest way to omit it by hand, and it would still reach the censored error. Firing on empty unconditionally — rejected, the entry's own reason: every pipeline converge would fail.

### 3. The diagnostic sits immediately before the join, not first in the role

*A Role's Absent Required Input Is Reported by Name* requires an unconditionally consumed input to be checked before any host-changing task. That cannot hold here: whether the key is needed is read from `tailscaled`, which the role's earlier tasks install and start. Reading status before installing would decide on a daemon that may not be running yet, and the `POLARITY` rule would then treat it as not connected and demand a key from a host that, once started, is on the tailnet.

So the delta states the conditional obligation as: under the consuming step's condition, before the consuming step. The tasks that precede it are the role's idempotent install and start, which a re-run with the key repeats as `ok`.

The message names `tailscale_auth_key`, says to pass it with `-e tailscale_auth_key=…` (stage 6.3 of `docs/bootstrap-a-new-host.md`), states that it is asked because this host is not on the tailnet, and says that if the host *is* on the tailnet its status could not be read, pointing at §6.3a. It interpolates nothing from the key, and the assert carries no `no_log` — that would censor the message this change exists to show; the assertion's text is the expression, not the value.

### 4. Two Molecule scenarios for the failure path; a static read for the shared condition

`ansible/roles/tailscale/molecule/absent-auth-key` converges with the key undefined. `empty-auth-key` makes two attempts in one converge, each in its own `block`/`rescue` with its own recorded outcome: one with `''`, the value an unset shell variable in `-e tailscale_auth_key=$KEY` produces, and one whitespace-only, so the trim is exercised too. Two attempts in one container rather than a third scenario, since the second attempt starts from exactly the state the first left — Tailscale installed, `tailscaled` at `NeedsLogin` — which is the state the assert reads. Both follow `hardening/absent-ssh-cidrs`: `converge.yml` wraps the role in `block`/`rescue` and records the failing task's name, action and message; `verify.yml` asserts the run failed, at an `assert` action, with a message naming `tailscale_auth_key` and containing `-e tailscale_auth_key`, and not with the censored result. Both use the repository's pinned image, the namespaced instance name and the explicit short `hostname` every scenario carries. Neither has an `idempotence` step — the converge fails by design — so each declares its `test_sequence` as `absent-ssh-cidrs` does. No `default` scenario is added: `molecule test --all` runs whatever scenarios a role has, and a converge that joins needs a real key.

The other half — not demanding the key when the host is joined — needs a host on a real tailnet. A `.github/tests` module asserts it statically instead: in the role's tasks, the join and the assert each have `when:` equal to the same single fact; that fact is set once, after the status read and before either; and no task before the assert references `tailscale_auth_key`.

`ansible-verify` discovers roles by the presence of `molecule/`, so the role joins its matrix with no workflow edit, and the required check context is the `ansible-verify` job, not the per-role matrix entry.

## Risks / Trade-offs

- [The scenarios fetch from `pkgs.tailscale.com` in CI] → The role already depends on it on every real converge; a failure there fails the scenario loudly at install, never green.
- [A future Tailscale release may refuse to start in a container] → Same: the scenario fails at the `systemd` task, not silently. The pin is raised deliberately, by a change that would see it.
- [A reader takes the scenarios as covering a rejected key] → The proposal and Non-Goals say they do not; §6.3a still covers that.

## Migration Plan

None. Every existing host is on the tailnet, so the next converge skips the new assert as it skips the join.
