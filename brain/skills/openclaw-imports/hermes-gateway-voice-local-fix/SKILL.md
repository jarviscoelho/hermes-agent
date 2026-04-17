---
name: hermes-gateway-voice-local-fix
description: "Fix Hermes gateway voice issues when local Whisper STT is poisoned by legacy stt.model=whisper-1, and switch TTS voice replies to pt-BR with a safe systemd restart/verification flow."
version: 1.0.0
author: Hermes
license: MIT
---

# Hermes gateway voice local fix

Use this when Telegram/Discord voice input or audio replies are broken on a Hermes gateway install using local STT/TTS.

## Trigger symptoms
- Voice messages fail with:
  - `Invalid model size 'whisper-1'`
- Telegram says local transcription failed before any real transcript is produced.
- User reports Hermes is replying with English TTS voice instead of pt-BR.
- Gateway runs under systemd and changes need a safe restart.

## Root cause pattern
Hermes moved to provider-specific STT config, but older config can still contain:

```yaml
stt:
  provider: local
  local:
    model: base
  openai:
    model: whisper-1
  model: whisper-1
```

That legacy flat key `stt.model: whisper-1` is an OpenAI API model name. If the gateway blindly passes it into local faster-whisper, transcription crashes.

## Fix approach

### 1) Verify runtime mode first
Check how the gateway is running.

```bash
systemctl status hermes-gateway.service --no-pager -l
systemctl cat hermes-gateway.service
```

Important facts to capture:
- service name
- `ExecStart`
- `WorkingDirectory`
- `HERMES_HOME`

Typical install:
- service: `hermes-gateway.service`
- working tree: `/root/.hermes/hermes-agent`
- config: `/root/.hermes/config.yaml`

### 2) Inspect active STT/TTS config
Read the active config file and look for conflicting legacy keys.

Bad pattern:
```yaml
stt:
  provider: local
  local:
    model: base
  openai:
    model: whisper-1
  model: whisper-1
```

Safe pattern for local CPU-friendly STT:
```yaml
stt:
  enabled: true
  provider: local
  local:
    model: small
  openai:
    model: whisper-1
```

For pt-BR TTS with Edge:
```yaml
tts:
  provider: edge
  edge:
    voice: pt-BR-FranciscaNeural
```

Notes:
- Remove the legacy flat `stt.model` when provider is local.
- `small` is the best practical speed/accuracy tradeoff on a small CPU-only VPS.
- Keep `openai.model: whisper-1` nested under `stt.openai` if OpenAI remains a fallback/reference config.

### 3) If code is still broken, patch the provider-aware resolver
The safe code path is:
- local/local_command -> prefer `stt.local.model`
- openai -> prefer `stt.openai.model`
- legacy `stt.model` must NOT poison local faster-whisper

Relevant files:
- `tools/transcription_tools.py`
- `gateway/run.py`
- `gateway/platforms/discord.py`

Implementation rule:
- centralize model resolution in `tools/transcription_tools.py`
- do NOT pre-resolve and inject a raw `model=` override from gateway call sites unless you are sure it is provider-safe

Regression tests to add/update:
- local provider ignores legacy `stt.model: whisper-1`
- openai provider may still honor legacy `stt.model: whisper-1`
- gateway voice paths call `transcribe_audio(path)` without unsafe model override

Targeted test command:
```bash
source venv/bin/activate
pytest tests/tools/test_transcription_tools.py tests/gateway/test_stt_config.py tests/gateway/test_voice_command.py -q
```

## Safe restart flow

### 1) Backup before touching runtime
```bash
TS=$(date -u +%Y%m%dT%H%M%SZ)
cp /root/.hermes/config.yaml /root/.hermes/config.yaml.$TS.bak
cd /root/.hermes/hermes-agent
git diff > /root/.hermes/hermes-agent-pre-restart-$TS.patch
```

Why:
- restart loads the current working tree, not just config
- if the repo is dirty, a restart deploys those local code changes too

### 2) Validate YAML before restart
```bash
/root/.hermes/hermes-agent/venv/bin/python - <<'PY'
import yaml, pathlib
p = pathlib.Path('/root/.hermes/config.yaml')
data = yaml.safe_load(p.read_text())
print('config YAML OK')
PY
```

### 3) Restart the gateway
```bash
systemctl restart hermes-gateway.service
```

### 4) Verify immediately
```bash
systemctl status hermes-gateway.service --no-pager -l
journalctl -u hermes-gateway.service -n 80 --no-pager
```

Expected:
- service is `active (running)`
- new PID appears
- no fresh `Invalid model size 'whisper-1'` errors after restart

## Validation checklist
After restart:
1. Send a short voice note.
2. Confirm transcript is real and no longer the fallback error.
3. Confirm TTS reply is in pt-BR instead of English.
4. If needed, inspect logs again:

```bash
journalctl -u hermes-gateway.service -n 120 --no-pager | grep -iE 'stt|transcrib|whisper|voice|tts'
```

## Rollback
If config caused the issue:
```bash
cp /root/.hermes/config.yaml.<timestamp>.bak /root/.hermes/config.yaml
systemctl reset-failed hermes-gateway.service || true
systemctl restart hermes-gateway.service
```

If the restart loaded bad local code from a dirty tree:
```bash
cd /root/.hermes/hermes-agent
git restore gateway/run.py tools/transcription_tools.py gateway/platforms/discord.py tests/gateway/test_stt_config.py tests/gateway/test_voice_command.py tests/tools/test_transcription_tools.py
systemctl restart hermes-gateway.service
```

## Practical recommendation
- STT local model: `small`
- TTS Edge voice: `pt-BR-FranciscaNeural`

That combo is the sane default for a BR Portuguese user on a modest CPU-only server.
