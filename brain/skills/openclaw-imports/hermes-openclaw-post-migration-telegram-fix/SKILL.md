---
name: hermes-openclaw-post-migration-telegram-fix
description: Fix Hermes Telegram after OpenClaw migration when bots are separate but Hermes still shares OpenClaw workspace or the hermes-gateway systemd service is broken.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [hermes, openclaw, telegram, migration, systemd, gateway, workspace]
    related_skills: [systematic-debugging, openclaw-to-hermes-migration-debugging]
---

# Hermes/OpenClaw post-migration Telegram fix

Use this when:
- Telegram was intentionally separated for Hermes vs OpenClaw
- but Hermes messaging still behaves like it is tied to OpenClaw
- or `hermes-gateway` is down after migration
- or Hermes still points at `~/.openclaw/workspace`

## Typical failure pattern

Seen in practice after migration:
- Hermes has its own `TELEGRAM_BOT_TOKEN`
- OpenClaw has a different Telegram token
- but Hermes `.env` still contains:

```bash
MESSAGING_CWD=/root/.openclaw/workspace
```

At the same time, `hermes-gateway.service` may be misaligned, for example:
- `User=marcos`
- `WorkingDirectory=/root/.hermes/hermes-agent`
- `HERMES_HOME=/home/marcos/.hermes`

That mismatch causes:
- `status=200/CHDIR`
- `Permission denied`
- Hermes gateway dead while OpenClaw gateway keeps running

## Goal

Make Hermes truly independent from OpenClaw without changing OpenClaw's bot/token.

## Safe workflow

1. Confirm the bots are actually different

Inspect both configs without exposing full secrets:
- `~/.hermes/.env`
- `~/.openclaw/openclaw.json`

Check:
- Hermes `TELEGRAM_BOT_TOKEN`
- Hermes `TELEGRAM_ALLOWED_USERS`
- Hermes `MESSAGING_CWD`
- OpenClaw Telegram token / allowlist / workspace

2. Inspect service/runtime state

```bash
systemctl status hermes-gateway --no-pager -l
systemctl cat hermes-gateway
journalctl -u hermes-gateway -n 80 --no-pager
ps -ef | grep -E 'hermes|openclaw' | grep -v grep
```

Look specifically for:
- `CHDIR` failures
- mixed `/root/...` and `/home/<user>/...` paths
- Hermes dead while `openclaw-gateway` is still active

3. Back up before editing

```bash
ts=$(date -u +%Y%m%dT%H%M%S)
mkdir -p ~/.hermes/backups/hermes-gateway-fix-$ts
cp -a ~/.hermes/.env ~/.hermes/backups/hermes-gateway-fix-$ts/.env.bak
cp -a /etc/systemd/system/hermes-gateway.service ~/.hermes/backups/hermes-gateway-fix-$ts/hermes-gateway.service.bak
```

4. Isolate Hermes workspace

Create a Hermes-owned workspace and stop using OpenClaw's:

```bash
mkdir -p ~/.hermes/workspace
```

Update `~/.hermes/.env`:

```dotenv
MESSAGING_CWD=/root/.hermes/workspace
```

Use the correct home prefix for the actual installation. Do not guess — inspect first.

5. Align `hermes-gateway.service` with reality

The service must use the same user/home/path as the installed Hermes runtime.

If Hermes is installed under `/root/.hermes`, a working shape is:

```ini
[Service]
User=root
Group=root
ExecStart=/root/.hermes/hermes-agent/venv/bin/python -m hermes_cli.main gateway run --replace
WorkingDirectory=/root/.hermes/hermes-agent
Environment="HOME=/root"
Environment="USER=root"
Environment="LOGNAME=root"
Environment="PATH=/root/.hermes/hermes-agent/venv/bin:/root/.hermes/hermes-agent/node_modules/.bin:/usr/bin:/root/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
Environment="VIRTUAL_ENV=/root/.hermes/hermes-agent/venv"
Environment="HERMES_HOME=/root/.hermes"
```

If Hermes is installed under `/home/<user>/.hermes`, then make every line consistently use that user/home instead.

Rule: never leave a mixed unit like `User=marcos` with `WorkingDirectory=/root/...`.

6. Reload and restart

```bash
systemctl daemon-reload
systemctl reset-failed hermes-gateway
systemctl start hermes-gateway
```

7. Validate

```bash
systemctl is-active hermes-gateway
systemctl show hermes-gateway -p User -p Group -p WorkingDirectory -p Environment --no-pager
journalctl -u hermes-gateway -n 50 --no-pager
```

Confirm:
- service is `active`
- `HERMES_HOME` matches the real Hermes install
- `MESSAGING_CWD` is not pointing at `.openclaw/workspace`
- OpenClaw bot/token was left untouched

## Proven findings from field use

- Separate Telegram tokens do not guarantee isolation if Hermes still shares OpenClaw workspace.
- The most dangerous leftover is `MESSAGING_CWD=/root/.openclaw/workspace`.
- Post-migration systemd units can inherit a broken mixture of old user/home values.
- In the observed case, OpenClaw gateway was alive and Hermes gateway was dead, creating the illusion that “Telegram Hermes is broken” when the real fault was service/path mismatch.

## Rollback

```bash
cp -a ~/.hermes/backups/hermes-gateway-fix-<timestamp>/.env.bak ~/.hermes/.env
cp -a ~/.hermes/backups/hermes-gateway-fix-<timestamp>/hermes-gateway.service.bak /etc/systemd/system/hermes-gateway.service
systemctl daemon-reload
systemctl reset-failed hermes-gateway
systemctl restart hermes-gateway
```

Optionally remove the Hermes workspace you created if reverting fully.

## Pitfalls

- Do not change OpenClaw token/config unless explicitly asked.
- Do not assume the migration report fixed runtime services; PM2/systemd remain independent.
- Do not trust a separate bot token as proof of operational separation.
- Do not edit service user/home/path piecemeal; align all of them together.
- If the install is not under `/root`, replace every path accordingly.

## Success criteria

- Hermes gateway is active
- Hermes uses its own workspace
- OpenClaw remains untouched
- Telegram test to Hermes bot succeeds after restart
