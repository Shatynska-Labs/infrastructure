# Derived from the change close-public-ssh-and-manage-sshd-explicitly's delta
# to iac-safety-hardening, MODIFIED requirement "Default-Deny Network
# Baseline", before any implementation of it existed. See that change's
# test-plan.md for the scenario-to-test mapping and the classification of each
# assertion below.
#
#   "An empty list of SSH source CIDRs SHALL be accepted and SHALL produce no
#    inbound SSH rule, rather than being refused as a lockout"
#
#   Scenario "No SSH sources produce no SSH rule":
#     WHEN the server module is given an empty list of SSH source CIDRs
#     THEN the plan SHALL succeed, and the firewall SHALL carry no inbound
#     rule for port 22
#
# Against the pre-change module every run in this file fails at the variable's
# non-empty validation, before any assertion executes. That failure
# establishes only that the empty list is still refused -- not that the
# assertions below are any good -- so read the first green run of this file,
# not its red one, as the evidence.
#
# hcloud_firewall.this.rule is a provider-typed set, so rules are matched with
# a `for` comprehension rather than by position, as firewall.tftest.hcl does.
#
# mock_provider avoids any real Hetzner API call -- see creation.tftest.hcl for
# the shared rationale. Every value below is declared in this file: the module
# has no shared test arrangement to take it from.

mock_provider "hcloud" {}

variables {
  environment       = "prod"
  name              = "web-01"
  server_type       = "cx22"
  image             = "ubuntu-24.04"
  location          = "fsn1"
  ssh_key_id        = "12345"
  ssh_allowed_cidrs = []
  tenant            = "main"
  firewall_name     = "main"
}

run "plan_accepts_an_empty_ssh_allowed_cidrs_and_emits_no_ssh_rule" {
  command = plan

  # SPECIFIED -- "the firewall SHALL carry no inbound rule for port 22". That
  # the plan succeeds at all is the scenario's other half, and is what this run
  # reaching its assertions establishes.
  assert {
    condition = !anytrue([
      for r in hcloud_firewall.this.rule : (
        r.direction == "in" && r.port == "22"
      )
    ])
    error_message = "hcloud_firewall.this carried an inbound port-22 rule although ssh_allowed_cidrs was empty -- an empty list must produce no SSH rule (Hetzner rejects an inbound rule with no source)"
  }

  # DERIVED -- with neither SSH nor web sources the default-deny firewall
  # enumerates nothing at all; any rule here is one nobody asked for.
  assert {
    condition     = length(hcloud_firewall.this.rule) == 0
    error_message = "hcloud_firewall.this carried rules with both ssh_allowed_cidrs and web_allowed_cidrs empty -- a default-deny firewall given no sources should enumerate no inbound rule"
  }

  # SPECIFIED -- the requirement's "Every server ... SHALL have an
  # hcloud_firewall attached" and "a server without a firewall is not
  # expressible", which an empty SSH list must not turn into an unattached or
  # absent firewall.
  assert {
    condition     = length(hcloud_server.this.firewall_ids) == 1
    error_message = "hcloud_server.this was not attached to exactly one firewall with ssh_allowed_cidrs empty -- closing public SSH must not detach the default-deny firewall"
  }
}

run "plan_empty_ssh_allowed_cidrs_leaves_the_web_rules_alone" {
  command = plan

  variables {
    web_allowed_cidrs = ["0.0.0.0/0"]
  }

  # SPECIFIED -- still no port-22 rule when other rules exist beside it.
  assert {
    condition = !anytrue([
      for r in hcloud_firewall.this.rule : (
        r.direction == "in" && r.port == "22"
      )
    ])
    error_message = "hcloud_firewall.this carried an inbound port-22 rule although ssh_allowed_cidrs was empty, once web_allowed_cidrs was set"
  }

  # DERIVED -- the SSH rule's being conditional must not take the web rules
  # with it: exactly HTTP and HTTPS remain.
  assert {
    condition     = length(hcloud_firewall.this.rule) == 2
    error_message = "hcloud_firewall.this did not carry exactly the HTTP and HTTPS rules with ssh_allowed_cidrs empty and web_allowed_cidrs set"
  }

  assert {
    condition = anytrue([
      for r in hcloud_firewall.this.rule : (
        r.direction == "in" && r.protocol == "tcp" && r.port == "443" &&
        r.source_ips == toset(var.web_allowed_cidrs)
      )
    ])
    error_message = "hcloud_firewall.this lost its inbound TCP/443 rule when ssh_allowed_cidrs was empty"
  }
}

run "plan_a_non_empty_ssh_allowed_cidrs_still_yields_one_scoped_ssh_rule" {
  command = plan

  variables {
    ssh_allowed_cidrs = ["203.0.113.0/24"]
  }

  # SPECIFIED -- scenario "SSH exposure is explicitly scoped": where the
  # firewall permits SSH, it does so only from the enumerated sources. Stated
  # here as well as in firewall.tftest.hcl because the rule is becoming
  # conditional, and the condition's other branch is what this pins.
  assert {
    condition = length([
      for r in hcloud_firewall.this.rule : r
      if r.direction == "in" && r.port == "22"
    ]) == 1
    error_message = "hcloud_firewall.this did not carry exactly one inbound port-22 rule for a non-empty ssh_allowed_cidrs"
  }

  assert {
    condition = anytrue([
      for r in hcloud_firewall.this.rule : (
        r.direction == "in" && r.protocol == "tcp" && r.port == "22" &&
        r.source_ips == toset(var.ssh_allowed_cidrs)
      )
    ])
    error_message = "hcloud_firewall.this's inbound TCP/22 rule was not scoped exactly to a non-empty ssh_allowed_cidrs"
  }
}

run "plan_still_rejects_ssh_open_to_all_ipv6_alongside_a_real_cidr" {
  command = plan

  # SPECIFIED -- "SHALL NOT permit SSH from 0.0.0.0/0", and the delta's
  # proposal: "The 0.0.0.0/0 / ::/0 prohibition stays". validations.tftest.hcl
  # already pins the IPv4 forms and the bare IPv6 form; the mixed IPv6 form is
  # the one removing the neighbouring non-empty validation could plausibly
  # disturb, and nothing else covers it.
  variables {
    ssh_allowed_cidrs = ["203.0.113.0/24", "::/0"]
  }

  expect_failures = [
    var.ssh_allowed_cidrs,
  ]
}
