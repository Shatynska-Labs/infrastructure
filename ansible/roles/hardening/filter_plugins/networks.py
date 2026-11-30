"""Filters for `hardening`: which configured SSH sources are not canonical.

UFW stores a source as the network it denotes, host bits cleared and IPv6
compressed. The reconcile in tasks/main.yml compares UFW's stored sources
against `hardening_ssh_allowed_cidrs` as strings, so an entry written any other
way -- `176.104.184.7/24` -- would be added, then not recognised as listed, and
deleted before UFW is enabled: a bootstrap converge would cut itself off. The
role refuses such an entry up front instead. Python's `ipaddress` is used
because `ansible.utils.ipaddr` needs `netaddr`, which nothing here pins.
"""

import ipaddress


def _is_canonical(entry):
    if not isinstance(entry, str):
        return False
    try:
        return str(ipaddress.ip_network(entry, strict=True)) == entry
    except ValueError:
        return False


def hardening_noncanonical_networks(entries):
    """Return the entries that are not a network written in canonical form."""
    return [entry for entry in entries if not _is_canonical(entry)]


class FilterModule:
    def filters(self):
        return {"hardening_noncanonical_networks": hardening_noncanonical_networks}
