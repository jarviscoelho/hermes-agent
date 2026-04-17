---
name: openclaw-to-hermes-migration-debugging
description: Diagnose and safely work around Hermes `claw migrate` failures caused by missing files or broken symlinks in an OpenClaw source tree.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [openclaw, hermes, migration, debugging, symlink, safe-workaround]
    related_skills: [systematic-debugging]
---

# OpenClaw -> Hermes migration debugging

Use this when `hermes claw migrate` fails during execute mode, especially with errors like `No such file or directory` for a path under `~/.openclaw/workspace/...`.

## What this skill is for

The migration command can succeed in `--dry-run` but still fail in real execution if the OpenClaw source tree contains broken symlinks or dangling references. There is no exposed CLI flag like `--skip-missing` or `--continue-on-error`.

## Fast diagnosis flow

1. Reproduce once

```bash
hermes claw migrate
```

If it prompts, confirm only if you are intentionally reproducing the failure.

2. Inspect the failing source path

```bash
python3 - <<'PY'
from pathlib import Path
p = Path('/path/from/error')
print('is_symlink', p.is_symlink())
print('exists', p.exists())
if p.is_symlink():
    print('readlink', p.readlink())
    print('resolved', p.resolve(strict=False))
PY
```

3. Check whether the real content exists elsewhere nearby

Typical pattern: a symlink was moved into a deeper folder (for example `memory/archive/`) but its relative target was not rewritten, so it now resolves to the wrong directory.

4. Preview migration safely

```bash
hermes claw migrate --dry-run --yes
```

Important: dry-run is useful for previewing conflicts and skipped items, but it does not prove execute-mode safety for broken links because no real file copy happens.

## Proven findings about `hermes claw migrate`

From inspecting the installed implementation:

- CLI supports:
  - `--source`
  - `--dry-run`
  - `--preset {user-data,full}`
  - `--overwrite`
  - `--migrate-secrets`
  - `--workspace-target`
  - `--skill-conflict {skip,overwrite,rename}`
  - `--yes`
- There is no user-facing `--skip-missing`, `--ignore-missing`, or `--continue-on-error`.
- Execute mode uses real `shutil.copy2(...)` and `shutil.copytree(...)` calls in the migration script.
- Broken symlinks inside selected source paths can abort the whole migration.

Relevant implementation file to inspect:

`~/.hermes/hermes-agent/optional-skills/migration/openclaw-migration/scripts/openclaw_to_hermes.py`

## Safest workaround

Do not patch the live `~/.openclaw` tree first unless explicitly desired.

Instead:

1. Make a sanitized copy of the OpenClaw source tree.
2. Remove or fix only the broken reference inside the copy.
3. Run migration against the sanitized copy with `--source`.

Example flow:

```bash
cp -a ~/.openclaw /tmp/openclaw-migration-sanitized
# then fix or remove the broken path inside /tmp/openclaw-migration-sanitized
hermes claw migrate --source /tmp/openclaw-migration-sanitized --yes
```

## Why this workaround is preferred

- avoids modifying the original OpenClaw state
- gives clean rollback: delete the temp copy
- isolates migration-only cleanup from live runtime data
- works around the lack of skip-missing behavior

## Specific root-cause pattern seen in practice

A file like:

`~/.openclaw/workspace/memory/archive/self-review-2026-02-23.md`

may actually be a broken symlink pointing to:

`project/self-review-2026-02-23.md`

From inside `memory/archive/`, that resolves incorrectly to:

`~/.openclaw/workspace/memory/archive/project/self-review-2026-02-23.md`

while the real file exists at:

`~/.openclaw/workspace/memory/project/self-review-2026-02-23.md`

This usually happens when a symlink is moved into a different directory without rewriting the relative target.

## Verification checklist

- failing path inspected
- symlink vs real file behavior confirmed
- `--dry-run --yes` reviewed
- source tree sanitized in a copy, not live
- execute-mode migration rerun with `--source <sanitized-copy>`
- confirm migration passes the previous failure point

## Pitfalls

- Do not trust exit code alone; the command can report migration failure in output even when shell exit behavior is misleading.
- Do not assume dry-run catches broken links.
- Do not use `bash hermes claw migrate`; `hermes` is a Python entrypoint, not a shell script.
