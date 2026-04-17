---
name: hermes-disk-cleanup
description: Clean up disk space in Hermes agent project by removing large dependency directories and caches.
category: devops
---

**When to run**: When `/` is close to full, after heavy scraping/rendering/model installs, or when the workspace has accumulated caches, runs, and legacy directories.

**Procedure**:

1. Audit disk usage first. Do not delete blind.
   ```bash
   df -h /
   for d in /root /tmp /var /home; do
     [ -e "$d" ] || continue
     echo "-- $d --"
     du -xhd1 "$d" 2>/dev/null | sort -hr | head -n 20
     echo
   done
   find ~ /workspace /opt /var /tmp -iname '*omniroute*' 2>/dev/null | head -n 200
   ```

2. Classify targets by risk.

   Low risk, high value:
   - `/root/.npm`
   - `/root/.cache`
   - `/tmp` temporary bundles and scratch dirs
   - `/var/cache/apt`
   - `/root/.pm2/logs`
   - old journald logs via `journalctl --vacuum-size=50M`

   Medium risk:
   - `/root/.openclaw/workspace-legacy-*`
   - old runs in `/root/.openclaw/workspace/apps/yt-automator-v2/runs`

   High risk:
   - large runtime envs like `/root/.openclaw/workspace/.venv-whisper`

   Important finding:
   - `omniroute` itself is usually tiny (`~23 MB` in this environment). Deleting it barely helps disk pressure. Treat it as a separate functional decision, not a space-saving move.

3. Clean low-risk targets first.
   ```bash
   rm -rf /root/.npm/*
   rm -rf /root/.cache/*
   find /tmp -mindepth 1 -maxdepth 1 \
     ! -name 'systemd-private-*' \
     ! -name 'openclaw' \
     ! -name 'openclaw-0' \
     ! -name 'hermes-*' \
     -mtime +3 -exec rm -rf {} +
   apt-get clean
   rm -rf /root/.pm2/logs/*
   journalctl --vacuum-size=50M
   ```

4. If more space is needed, remove legacy snapshots.
   ```bash
   rm -rf /root/.openclaw/workspace-legacy-YYYYMMDD-HHMMSS
   ```
   Prefer verifying size first with `du -sh`.

5. For `yt-automator-v2/runs`, keep only recent runs and utility artifacts.
   Practical rule that worked well here:
   - keep the newest ~6 runs
   - keep `manual-artifacts`, validation folders/files, and current server log
   - remove the rest

   Inspect first:
   ```bash
   du -xhd1 /root/.openclaw/workspace/apps/yt-automator-v2/runs 2>/dev/null | sort -hr | head -n 50
   ```

6. Do not remove `.venv-whisper` unless explicitly approved.
   It can free ~5 GB, but may break Whisper/STT until rebuilt.

7. Verify after cleanup.
   ```bash
   df -h /
   du -sh /root/.openclaw/workspace/.venv-whisper 2>/dev/null || true
   systemctl --user is-active omniroute 2>/dev/null || true
   ```

**Reusable expectations from this environment**:
- Biggest wins came from `.npm`, `.cache`, `/tmp`, `workspace-legacy-*`, and old `yt-automator-v2/runs`.
- `omniroute` was not a meaningful disk hog.
- A realistic aggressive cleanup can reclaim ~10–12 GB without touching `.venv-whisper`.

**Pitfalls**:
- `df` can differ wildly from `du`; if freed space looks wrong, check for deleted-but-open files with `lsof +L1`.
- Do not commit cleanup-generated local state like caches, sqlite `-wal/-shm`, audio temp files, or tool scratch dirs.
- PM2 may look broken for CLI use if `node` is missing from shell PATH even though services are still running; verify runtime separately instead of assuming cleanup broke it.

**Verification**:
- Compare `df -h /` before vs after.
- Confirm critical services still run (`omniroute`, other app supervisors as needed).
- Confirm high-risk envs you intended to preserve are still present, especially `.venv-whisper`. 