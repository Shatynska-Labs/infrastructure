## Why

**A converge that needs to join a host to the tailnet and has no auth key fails with a message that says nothing.** `tailscale_auth_key` is consumed only by the `tailscale` role's *Bring the host onto the tailnet*, which carries `no_log: true` because its command holds the key. When the key was not supplied, that task fails with Ansible's `censored` result, and an operator cannot tell an absent key from a rejected, expired or truncated one without going to the host (`docs/bootstrap-a-new-host.md` §6.3a). The first converge of a new host — the one an operator runs by hand, `-e tailscale_auth_key=…` — is where it is likeliest.

*A Role's Absent Required Input Is Reported by Name* (`iac-host-configuration`) deliberately excluded this class: the input is consumed only when the host is not already on the tailnet, so asserting it unconditionally would break every re-converge of a joined host, including every pipeline converge, which passes `tailscale_auth_key=''` by design. The requirement says reporting that class well "is a separate obligation this requirement does not make". This change makes it.

This takes up the backlog entry `report-an-absent-tailscale-auth-key`, recorded by `fix-volume-discovery-and-consistency` (its design.md Decision 3a). It advances no workstream; none names it.

## What Changes

- **The `tailscale` role reports an unsupplied auth key by name, on exactly the runs that would join.** The join condition — the four-limb read of `tailscale status --json` — is computed once into a fact; an `assert` immediately before the join and the join itself both run under that fact alone. On a run that will join, an undefined, non-string or blank `tailscale_auth_key` fails at the assert with a message naming the input and how to supply it; on a run that will not join, nothing reads the key.
- **Empty is "not supplied" here.** `tailscale up --authkey=` cannot join, so the role gives an empty value no meaning. That is safe for the pipeline because the pipeline's `''` reaches the assert only on a host it already reached over the tailnet, where the join does not run — save a joined host whose status cannot be read, which now fails at the named diagnostic instead of the censored join, and under `--check` fails where it used to pass (design.md Decision 2).
- **The role gets its first Molecule scenarios**: the join attempted with the key undefined, and with it empty and whitespace-only. Both converge a container whose `tailscaled` runs and reports `NeedsLogin`, and assert the run stopped at the named diagnostic rather than at the censored join.
- A static check in `.github/tests` that the diagnostic and the join share one condition, stated once, since no container can be a host already on the tailnet.
- `docs/bootstrap-a-new-host.md` (the auth-key row and §6.3a), `.github/workflows/host-converge.yml`'s comment on the empty key, and the role's comments that say it has no scenario are corrected.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `iac-host-configuration`: *A Role's Absent Required Input Is Reported by Name* gains the obligation it set aside — an input consumed only under a condition is reported by name, under that condition and no other, before the task that consumes it.

## Impact

- `ansible/roles/tailscale/tasks/main.yml`: one `set_fact` carrying the join condition, one `assert`, the join's `when:` reduced to the fact; comments.
- `ansible/roles/tailscale/molecule/`: two new scenarios. `ansible-verify` discovers the role and runs them; the registered check context is the job, not the matrix, so branch protection is unaffected.
- `.github/tests`: one new module.
- `docs/bootstrap-a-new-host.md`, `.github/workflows/host-converge.yml` (comment only), `ansible/roles/tailscale/README.md`.
- No host's state changes. Every existing host is on the tailnet, so a converge after merge skips both the diagnostic and the join, exactly as it skips the join today.
