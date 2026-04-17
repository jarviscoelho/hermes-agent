---
name: yt-automator-napkin
description: Repo-specific guardrails and validation rules for yt-automator-v2. Use when the user asks to inspect, change, debug, plan, review, or operate anything in apps/yt-automator-v2, especially planner, render, jobs, preview, assets, plugins, providers, subtitles, or validation behavior.
---

# yt-automator napkin

1. Read `/root/.openclaw/workspace/apps/yt-automator-v2/.claude/napkin.md` before doing work related to `apps/yt-automator-v2`.
2. Re-prioritize the napkin notes on every read and apply only the items relevant to the current task.
3. Preserve the repo contracts:
   - keep `OPENCLAW_*` integration externalized
   - keep planner/validator/render/job contracts stable unless the task explicitly changes them
   - keep plugin slots/state in the app workflow instead of ad hoc env hacks
4. Match validation to the change:
   - planner/render/job code change: `python3 -m py_compile $(find backend -type f -name '*.py') scripts/plan_from_script.py`
   - runtime-facing change: `curl -s http://127.0.0.1:8787/health`
   - preview/player change: verify in browser/Playwright, not only by reading files
   - subtitle style/path change: verify plan, timeline, and SRT together
   - scene/planner change that passes schema: audit the visual/contact-sheet output before calling it done
5. Prefer cheap/local preview paths before paid providers when the task is only to inspect or iterate.
6. Before saying the app is not runnable, check the live runtime first: verify `curl -s http://127.0.0.1:8787/health` and inspect the port/process on `127.0.0.1:8787`. If a healthy instance is already up, report that factual state instead of relying only on static import or dependency checks.
6. If a requested change affects runtime, auth, routing, data, or cost, stop and define impact, rollback, and validation first.
7. Current hub reality can drift from stale Tailscale Serve mappings. Verify the live Hub directly on `http://<tailnet-host>:8790/` (or `http://127.0.0.1:8790/` locally) before assuming the old `tailscale serve` root proxy to port 3000 is the product entrypoint.
8. When debugging yt-automator availability or runaway logs, verify whether the live stack is actually managed by systemd (`yt-automator-backend.service`, `yt-automator-v2-hub.service`) before trusting PM2. A stale PM2 process named `yt-automator` may still exist pointing at legacy path `/root/yt-automator/backend` with command `.venv/bin/python -m uvicorn main:app --port 8020`; if `.venv/bin/python` or `main.py` is missing there, PM2 will crash-loop with exit 127 and flood `/root/.pm2/logs/yt-automator-error.log` plus `/root/.pm2/pm2.log`.
9. For PM2 log-growth incidents, inspect `pm2 describe yt-automator`, `pm2 jlist`, `/root/.pm2/logs/yt-automator-error.log`, and `/root/.pm2/pm2.log` before touching app code. If the problem is a stale PM2 entry, treat it as operational drift, not an application bug.
10. Ensure PM2 log rotation is installed/configured on hosts using PM2. Preferred baseline: `pm2-logrotate` with `max_size=10M`, `retain=14`, `compress=true`, daily rotation, and module rotation enabled.
11. Keep communication direct, practical, and biased toward simpler solutions.
