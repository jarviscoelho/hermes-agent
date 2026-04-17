---
name: playwright-orphan-cleanup
description: Safely detect, remove, and prevent stale orphaned Playwright/Chromium process trees from exhausting RAM on a VPS.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [playwright, chromium, ram, memory, cleanup, systemd, vps, orphan-processes]
    related_skills: [systematic-debugging, playwright-cli]
---

# Playwright orphan cleanup

Use this when:
- RAM usage on a VPS spikes unexpectedly
- `node` + `chrome/chromium` dominate memory
- Playwright browser jobs appear to be leaking or not shutting down
- you need an automatic cleanup that avoids killing active jobs

## Typical field pattern

Observed in practice:
- top RAM consumers were multiple Playwright CLI daemons and Chromium children
- roots looked like:
  - `/usr/bin/node ... playwright/cli.js run-cli-server ...`
- descendants were headless Chromium processes with Playwright temp profiles
- stale roots had one or more of these signals:
  - `PPID=1`
  - parent session already gone or in `closing`
  - uptime measured in days
  - not attached to a live systemd service
- combined RAM impact reached multiple GiB

## Goal

Free RAM safely by targeting only stale orphaned Playwright/Chromium trees, then prevent recurrence with conservative automation.

## Fast triage

Check overall memory and top consumers:

```bash
free -h
ps -eo pid,comm,%mem,rss,etime,cmd --sort=-rss | head -n 20
ps -eo comm,rss --sort=-rss | awk 'NR>1 {sum[$1]+=$2} END {for (k in sum) print k, sum[k]}' | sort -k2 -nr | head -n 10
```

If `node` and `chrome` dominate, inspect likely roots:

```bash
ps -eo pid,ppid,etimes,lstart,comm,cmd --sort=-rss | grep -E 'playwright|chrome|chromium' | grep -v grep
```

## Confirm they are safe cleanup candidates

Treat a Playwright root as stale only if all are true:
1. command line matches Playwright/Chromium, for example:
   - `playwright/cli.js run-cli-server`
   - Chromium with `--user-data-dir=/tmp/playwright...`
2. process is old enough to be suspicious
   - recommended default: older than 6 hours
3. process is orphaned
   - `PPID=1` or parent no longer exists
4. process is not a known live service
   - verify core services separately before touching anything

Useful checks:

```bash
ps -p <PID> -o pid=,ppid=,etimes=,lstart=,comm=,args=
pstree -aps <PID>
cat /proc/<PID>/cgroup
systemctl --type=service --state=running --no-pager --no-legend
loginctl session-status <session-id>
```

In the field case, orphaned Playwright trees were tied to old SSH sessions stuck in `closing`, which made them strong cleanup candidates.

## Manual cleanup procedure

1. Reconfirm target roots still match expected cmdlines.
2. Send `SIGTERM` to each root.
3. Wait briefly.
4. Terminate descendants if they remain.
5. Use `SIGKILL` only on stubborn leftovers.
6. Recheck memory and service health.

Example:

```bash
kill -TERM <root_pid>
sleep 2
pkill -TERM -P <root_pid> || true
sleep 5
kill -KILL <still_running_pid> || true
```

## Protected services checklist

Before and after cleanup, verify anything critical that must survive, for example:

```bash
systemctl is-active hermes-gateway yt-automator-backend yt-automator-v2-hub
systemctl --user is-active openclaw-gateway
```

Adjust service names to your environment.

## Automatic cleanup: recommended design

Use a standalone root-owned script plus a systemd timer.

Conservative policy:
- only target processes older than 6 hours
- only target orphaned roots (`PPID=1` or dead parent)
- only target roots whose command lines clearly match Playwright/Chromium
- for Chromium, require Playwright temp profile marker like:
  - `--user-data-dir=/tmp/playwright...`
- kill root first, then descendants
- support `--dry-run`
- use a lock file to avoid overlapping runs
- log both to file and journald/syslog

## Proven implementation shape

Install script:
- `/usr/local/sbin/playwright-orphan-cleanup`

Install units:
- `/etc/systemd/system/playwright-orphan-cleanup.service`
- `/etc/systemd/system/playwright-orphan-cleanup.timer`

Recommended timer settings:

```ini
[Timer]
OnCalendar=hourly
RandomizedDelaySec=10m
Persistent=true
```

## Validation workflow

Run all of these:

```bash
bash -n /usr/local/sbin/playwright-orphan-cleanup
/usr/local/sbin/playwright-orphan-cleanup --dry-run --verbose
/usr/local/sbin/playwright-orphan-cleanup --verbose
systemctl start playwright-orphan-cleanup.service
systemctl status playwright-orphan-cleanup.service --no-pager
systemctl status playwright-orphan-cleanup.timer --no-pager
systemctl list-timers playwright-orphan-cleanup.timer --all --no-pager
```

If there are no stale candidates, a healthy dry-run should report that explicitly.

## Field result worth remembering

In the observed VPS incident:
- 6 orphaned Playwright/Chromium trees were consuming roughly 4.6 GiB RSS
- cleanup reduced used RAM from about 5.6 GiB to 2.2 GiB
- about 3.4 GiB was reclaimed
- critical services stayed active

That is the signature of browser automation garbage, not a core service memory emergency.

## Pitfalls

- Do not kill all `node` or all `chrome` processes blindly. That is how you shoot your own foot off.
- Do not touch active systemd services just because they use memory.
- Do not rely only on command names; use age + orphaned state + cmdline markers together.
- With `set -e`, helper logging functions must always return success, or your service can fail for a stupid reason.
- Validate the timer after fixing the script; a syntactically valid script can still fail under systemd.

## Success criteria

- stale Playwright/Chromium trees are gone
- RAM drops materially after cleanup
- protected services remain active
- automated hourly cleanup is installed and no-ops safely when there is nothing stale to remove
