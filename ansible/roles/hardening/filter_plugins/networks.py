"""Filters for `hardening`'s public SSH reconcile (tasks/main.yml).

The reconcile reads `ufw show added`, whose lines are the `ufw ...` commands
that created each rule, and deletes every rule admitting 22/tcp from a source
that is neither configured nor the tailnet. Two things make that comparison
easy to get wrong, and both live here rather than in Jinja regexes:

- **UFW's form of a source differs from an operator's.** UFW stores the
  network an entry denotes, host bits cleared, IPv6 compressed -- and a single
  address WITHOUT its `/32` or `/128`. An entry written any other way would be
  added, not recognised as configured, and deleted before UFW is enabled,
  cutting a bootstrap converge off. So a non-canonical entry is refused up
  front, and both sides are compared in UFW's form.
- **What admits 22/tcp** is a question about a tokenised rule: a destination
  port or range or list covering 22, the `ssh` service, or the `OpenSSH`
  profile, over TCP or any protocol, with or without a comment -- and a
  `from X port 22` is a SOURCE port, which admits nothing to sshd.

Python's `ipaddress` is used because `ansible.utils.ipaddr` needs `netaddr`,
which nothing here pins.
"""

import ipaddress
import shlex

ANYWHERE = "Anywhere"
_ADMITTING_ACTIONS = ("allow", "limit")
_SSH_PROFILES = ("openssh", "ssh")


def _network(entry):
    if not isinstance(entry, str):
        return None
    try:
        return ipaddress.ip_network(entry, strict=True)
    except ValueError:
        return None


def _ufw_form(network):
    if network.prefixlen == network.max_prefixlen:
        return str(network.network_address)
    return str(network)


def hardening_noncanonical_networks(entries):
    """Entries that are not a network written canonically (host bits clear,
    IPv6 compressed, an explicit prefix length)."""
    bad = []
    for entry in entries:
        network = _network(entry)
        if network is None or str(network) != entry:
            bad.append(entry)
    return bad


def hardening_ufw_sources(entries):
    """Canonical entries in the form `ufw show added` prints them."""
    return [_ufw_form(_network(entry)) for entry in entries if _network(entry)]


def _port_spec_admits_22(spec):
    port_part, _, protocol = spec.partition("/")
    if protocol and protocol.lower() != "tcp":
        return False
    for item in port_part.split(","):
        item = item.strip().lower()
        if item == "ssh":
            return True
        low, sep, high = item.partition(":")
        if sep and low.isdigit() and high.isdigit():
            if int(low) <= 22 <= int(high):
                return True
        elif item.isdigit() and int(item) == 22:
            return True
    return False


def hardening_ufw_ssh_rule_source(line):
    """The source, in UFW's form, of a `ufw show added` line admitting 22/tcp;
    an empty string for any other line."""
    try:
        tokens = shlex.split(line)
    except ValueError:
        return ""
    if len(tokens) < 3 or tokens[0] != "ufw" or "route" in tokens:
        return ""
    if tokens[1] not in _ADMITTING_ACTIONS:
        return ""
    rest = tokens[2:]
    if "comment" in rest:
        rest = rest[: rest.index("comment")]

    def after(words, word):
        if word in words and words.index(word) + 1 < len(words):
            return words[words.index(word) + 1]
        return None

    protocol = after(rest, "proto")
    if protocol is not None and protocol.lower() != "tcp":
        return ""

    if "from" in rest or "to" in rest:
        source = after(rest, "from") or ANYWHERE
        # Only what follows `to` is the destination; a `port` before it is
        # the source port.
        destination = rest[rest.index("to") + 1:] if "to" in rest else []
        port = after(destination, "port")
        app = after(destination, "app")
        if port is not None:
            admits = _port_spec_admits_22(port)
        elif app is not None:
            admits = app.lower() in _SSH_PROFILES
        else:
            admits = False
    else:
        # Simple form: `ufw allow [in] [on IFACE] <port[/proto]|service|profile>`.
        words = [w for w in rest if w not in ("in", "log", "log-all")]
        if "on" in words:
            del words[words.index("on"):words.index("on") + 2]
        if "out" in words or len(words) != 1:
            return ""
        source = ANYWHERE
        admits = (
            _port_spec_admits_22(words[0]) or words[0].lower() in _SSH_PROFILES
        )
    if not admits:
        return ""
    network = _network(source)
    return _ufw_form(network) if network is not None else source


class FilterModule:
    def filters(self):
        return {
            "hardening_noncanonical_networks": hardening_noncanonical_networks,
            "hardening_ufw_sources": hardening_ufw_sources,
            "hardening_ufw_ssh_rule_source": hardening_ufw_ssh_rule_source,
        }
