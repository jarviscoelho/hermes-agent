---
name: facebook-groups
description: Prepare Hermes for future Facebook Groups browsing/posting by validating the local Playwright/Chromium runtime and reserving safe session storage paths. This skill intentionally does not authenticate to Facebook.
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
prerequisites:
  commands: [node, npm, npx]
metadata:
  hermes:
    tags: [facebook, groups, playwright, browser, session]
---

# Facebook Groups — session-ready without logging in yet

This skill is intentionally preparation-only.

It is for:
- validating the local Node + Playwright + Chromium runtime
- reserving a stable place for future Facebook session persistence
- checking that Hermes can later plug in a session via a persistent Chromium profile or `storageState`

It is not for:
- logging in to Facebook now
- bypassing auth
- scraping private groups without a valid session

## Doctor / checklist

Run the local doctor:

```bash
source venv/bin/activate
python scripts/facebook-groups-doctor.py --prepare
```

What it checks:
- `node`, `npm`, and `npx` availability
- repo-local `playwright` CLI availability
- Chromium browser download presence
- headless Chromium launch smoke test
- future session paths under the active Hermes home

Optional unauthenticated navigation probe:

```bash
python scripts/facebook-groups-doctor.py --probe-facebook
```

That probe only opens the public Facebook Groups landing page and does not log in.

## Future session paths

The doctor reserves these paths under the active Hermes home:

- `~/.hermes/browser-sessions/facebook-groups/chromium-profile/`
- `~/.hermes/browser-sessions/facebook-groups/storage-state.json`
- `~/.hermes/browser-sessions/facebook-groups/cookies.json`
- `~/.hermes/browser-sessions/facebook-groups/session-metadata.json`

If `HERMES_HOME` points somewhere else, the doctor uses that location instead.

## Two supported future plug-in strategies

### 1) Persistent Chromium profile

Use this when a later workflow needs the exact browser profile on disk:

- launch Playwright with `launchPersistentContext()`
- point it at `chromium-profile/`
- keep that directory out of git and out of shared logs

### 2) `storageState`

Use this when a later workflow can restore cookies/storage into a fresh context:

- save state into `storage-state.json`
- optionally also export cookies into `cookies.json`
- keep both files private and mode `0600`

## Minimal future integration contract

A later Facebook automation step should be able to accept either:
- `persistent_context_dir=<...>/chromium-profile`
- `storage_state=<...>/storage-state.json`

The doctor creates placeholders so that future plumbing can target stable paths now without authenticating today.

## Low-risk install rule

Only install what is necessary:

```bash
npx playwright install chromium
```

Do not install broader browser bundles unless a later feature actually needs them.

## Verification

Preparation-only local verification:

```bash
python scripts/facebook-groups-doctor.py
```

Expected healthy result:
- Playwright version prints successfully
- Chromium executable exists
- Chromium launch smoke test passes
- reserved session paths exist after `--prepare`
- no Facebook login occurs
