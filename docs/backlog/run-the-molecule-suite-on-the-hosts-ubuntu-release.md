---
kind: change
waits_on: []
design_with: []
workstream: make-molecule-ci-test-every-scenario-on-the-hosts-release
recorded_by: close-public-ssh-and-manage-sshd-explicitly
re_checked: 2026-11-30
---

Every Molecule scenario converges `geerlingguy/docker-ubuntu2204-ansible` (Ubuntu 22.04, OpenSSH 8.9), while both hosts run Ubuntu `resolute` (OpenSSH 10.2p1). A role's behaviour that depends on a package version is therefore verified against a version no host runs, and a scenario can pass on exactly the property a real converge fails.

That happened on 2026-11-30: `hardening`'s assertion that `sshd -T` reports `permitrootlogin without-password` passed in `sshd-key-only` and failed every post-merge converge of PR #335 on both hosts (runs 46463878791, 46463921320), because OpenSSH 10.2 prints the same value as `prohibit-password`. The fix accepted both names; the gap that let it through is still open, and the `tailscale` role's apt pin is already chosen for `resolute` while its scenarios install from the `jammy` source.

What is needed is a scenario image on the hosts' release, digest-pinned like the current one. Every scenario names one digest, and `.github/tests` asserts that scenarios naming one repository name one digest, so changing the image is a decision over the whole suite, not one scenario.

- **Kind**: needs a decision on the image (a published `resolute` image, or one built and pinned here) and may owe a delta to the pipeline's requirement on scenario images; it touches every scenario.
- **Recorded by**: `close-public-ssh-and-manage-sshd-explicitly`'s fix (its task 5.2a), which corrected the one assertion and could not change the suite's image within its scope.
