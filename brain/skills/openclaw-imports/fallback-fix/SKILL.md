# fallback-fix

Skill para corrigir/reconfigurar a ordem de modelos fallback do OpenClaw.

## Instalação

```bash
# Via ClawHub (quando publicado)
openclaw skills install fallback-fix

# Ou localmente
openclaw skills add ~/.openclaw/workspace/skills/fallback-fix
```

## Uso

### Ver configuração atual
```bash
openclaw skills run fallback-fix
```

### Restaurar/Reconfigurar fallbacks
```bash
openclaw skills run fallback-fix --restore
```

## Configuração Aplicada

- **Primary**: `kimi-coding/k2p5`
- **Fallbacks** (ordem):
  1. `openai-codex/gpt-5.3-codex`
  2. `minimax/MiniMax-M2.7`
  3. `anthropic/claude-opus-4-6`
  4. `zai/glm-4.7`
  5. `anthropic/claude-sonnet-4-6`
  6. `openai-codex/gpt-5.2`

## Scripts

- `scripts/fallback-fix.sh` - Script principal de configuração
