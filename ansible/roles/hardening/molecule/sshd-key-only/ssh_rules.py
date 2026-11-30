#!/usr/bin/env python3
"""Print, as JSON, every UFW rule on this host that admits SSH (22/tcp).

Test arrangement for this Molecule scenario only, run on the instance through
`ansible.builtin.script`. Declared here because the project has no shared test
arrangement; recorded under *Missing shared arrangement* in the change
`close-public-ssh-and-manage-sshd-explicitly`'s test-plan.md.

It reads `ufw show added`, whose lines are the `ufw ...` commands that created
each rule, so it sees a rule whether or not UFW is enabled. A rule admits SSH
when it allows (or limits) traffic to port 22 over TCP or over any protocol,
whether it names the port, the `ssh` service, or the `OpenSSH` application
profile. A rule naming no source admits SSH from `Anywhere`.

Output: [{"source": "<cidr or Anywhere>", "rule": "<the ufw line>"}, ...]
"""

import json
import shlex
import subprocess
import sys

ADMITTING_ACTIONS = {"allow", "limit"}
SSH_APPLICATIONS = {"openssh", "ssh"}
SSH_SERVICE_NAMES = {"ssh"}
ANYWHERE = "Anywhere"


def _port_spec_admits_22(spec):
    """`22`, `22/tcp`, `ssh`, `20:30/tcp`, `22,80/tcp` -> True; `22/udp` -> False."""
    port_part, _, protocol = spec.partition("/")
    if protocol and protocol.lower() != "tcp":
        return False
    for item in port_part.split(","):
        item = item.strip().lower()
        if item in SSH_SERVICE_NAMES:
            return True
        if ":" in item:
            low, _, high = item.partition(":")
            if low.isdigit() and high.isdigit() and int(low) <= 22 <= int(high):
                return True
        elif item.isdigit() and int(item) == 22:
            return True
    return False


def ssh_rule(line):
    """The rule's source if `line` admits SSH, else None."""
    try:
        tokens = shlex.split(line)
    except ValueError:
        return None
    if not tokens or tokens[0] != "ufw" or "route" in tokens:
        return None
    actions = [i for i, t in enumerate(tokens) if t in ADMITTING_ACTIONS]
    if not actions:
        return None
    rest = tokens[actions[0] + 1:]

    def after(word):
        if word in rest:
            index = rest.index(word)
            if index + 1 < len(rest):
                return rest[index + 1]
        return None

    source = after("from") or ANYWHERE
    protocol = after("proto")
    if protocol is not None and protocol.lower() != "tcp":
        return None

    if "from" in rest or "to" in rest:
        port = after("port")
        application = after("app")
        if port is not None:
            return source if _port_spec_admits_22(port) else None
        if application is not None:
            return source if application.lower() in SSH_APPLICATIONS else None
        return None

    # The simple form: `ufw allow [in|out] [on IFACE] [log|log-all] SPEC`.
    remaining = list(rest)
    while remaining:
        head = remaining[0]
        if head in ("in", "out", "log", "log-all"):
            remaining.pop(0)
        elif head == "on" and len(remaining) > 1:
            del remaining[:2]
        else:
            break
    if not remaining:
        return None
    spec = remaining[0]
    if spec.lower() in SSH_APPLICATIONS or _port_spec_admits_22(spec):
        return source
    return None


def main():
    output = subprocess.run(
        ["ufw", "show", "added"], capture_output=True, text=True, check=True
    ).stdout
    rules = []
    for line in output.splitlines():
        line = line.strip()
        source = ssh_rule(line)
        if source is not None:
            rules.append({"source": source, "rule": line})
    json.dump(rules, sys.stdout)


if __name__ == "__main__":
    main()
