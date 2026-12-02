# Rebooting a host for a pending update

Unattended security updates install on both hosts every day. An update to the kernel or a core library does not take effect until the host reboots, and marks that with `/run/reboot-required`. The platform alerts with **`HostRebootPending`** once a reboot has been pending for more than 30 hours. This runbook is what that alert asks for.

**Production never reboots itself**: its `hardening_automatic_reboot` is `false`. A reboot is an outage of every application on the host (about forty seconds, measured 2026-09-16), so you choose when. **Staging reboots itself at 03:00 UTC** when a reboot is pending, so normally nothing in this runbook applies to it. If `HostRebootPending` fires on staging, the window did not clear the reboot — for example, the marker came from something other than the daily upgrade run — and staging is rebooted by hand exactly as below.

The policy is declared in `ansible/inventory/group_vars/<environment>.yml` and is owned by the `hardening` role (see its README). Requirement: *Unattended Security Updates Run Under a Declared Reboot Policy* in `openspec/specs/iac-host-configuration/spec.md`.

## 1. See what is pending

Over the tailnet, with your operator account (no `sudo` needed):

```sh
# Linux, macOS, WSL — and the same line in Windows PowerShell
ssh shatynska-main-production 'cat /run/reboot-required.pkgs; uptime'
```

The packages listed are why. A kernel, `libc6` or `systemd` means the running host is unpatched for them until it reboots.

## 2. Choose a time

Pick a time when the applications on that host can be unavailable for a minute. Do not reboot while a platform deploy or a host converge is running: check the repository's Actions tab for a running `Platform Deploy` or `Host Converge` first.

## 3. Reboot

As root, over the tailnet. Operator accounts hold no `sudo`, so the root key is the only way:

```sh
# Linux, macOS, WSL
ssh -i ~/.ssh/shatynska-root root@main-production systemctl reboot
```

```powershell
# Windows PowerShell
ssh -i "$HOME\.ssh\shatynska-root" root@main-production systemctl reboot
```

The connection drops; that is expected.

## 4. Verify

Wait about a minute, then:

```sh
# Linux, macOS, WSL — and the same line in Windows PowerShell
ssh shatynska-main-production 'uptime; test -e /run/reboot-required && echo STILL PENDING || echo no reboot pending; cat /var/lib/host-metrics/reboot-required.prom; findmnt /mnt/main; docker ps --format "{{.Names}}\t{{.Status}}"'
```

It worked when:

- `uptime` shows minutes, and `no reboot pending` is printed;
- the metric file reads `host_reboot_required 0`;
- `findmnt` shows the data volume mounted at `/mnt/main`;
- every container shows `Up` and, where it has a healthcheck, `(healthy)`. Give it another minute if some still show `(health: starting)`;
- `HostRebootPending` is no longer active. Within a few minutes of the boot, this prints only `status":"success`:

  ```sh
  # Linux, macOS, WSL — and the same line in Windows PowerShell
  ssh shatynska-main-production 'docker exec platform-prometheus-1 wget -qO- localhost:9090/api/v1/alerts | grep -o -e alertname.:.HostRebootPending -e status.:.success || echo Prometheus not reachable'
  ```

  A line `alertname":"HostRebootPending` means the alert is still active. `Prometheus not reachable` means the check itself failed: wait for the containers to show `(healthy)` and run it again.

  Do not wait for Slack to post `[RESOLVED]`. Alertmanager runs on the host and restarts with it, keeping no memory of what was firing, so the `[FIRING]` message is the last one Slack gets for that alert (observed on staging, 2026-12-02). The backlog entry `resolve-alerts-firing-across-a-host-reboot` covers this.

If a container is not back, or `/mnt/main` is not mounted, that is an incident in its own right. `docs/runbook-rebuild.md` covers the host, and the platform's own alerts name the service.

For staging, replace `main-production` with `main-staging` throughout.
