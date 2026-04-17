#!/usr/bin/env python3
"""Facebook Groups browser/session doctor for Hermes.

Low-risk local checks only by default:
- no Facebook login
- no credential printing
- no network navigation unless --probe-facebook is passed
- optional --prepare creates local session/persistence directories only

This validates the local Node/Playwright runtime and the filesystem layout that
will later hold a plugged-in Facebook session.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Iterable

from hermes_constants import display_hermes_home, get_hermes_home

HERMES_HOME = get_hermes_home()
DISPLAY_HOME = display_hermes_home()
SESSION_ROOT = HERMES_HOME / "browser-sessions" / "facebook-groups"
PROFILE_DIR = SESSION_ROOT / "chromium-profile"
STORAGE_STATE_PATH = SESSION_ROOT / "storage-state.json"
COOKIE_EXPORT_PATH = SESSION_ROOT / "cookies.json"
METADATA_PATH = SESSION_ROOT / "session-metadata.json"

OK = "\033[92m✓\033[0m"
WARN = "\033[93m!\033[0m"
FAIL = "\033[91m✗\033[0m"


def print_check(label: str, ok: bool, detail: str = "") -> None:
    symbol = OK if ok else FAIL
    print(f"  {symbol} {label}" + (f"  ({detail})" if detail else ""))


def print_warn(label: str, detail: str = "") -> None:
    print(f"  {WARN} {label}" + (f"  ({detail})" if detail else ""))


def section(title: str) -> None:
    print(f"\n\033[1m{title}\033[0m")


def run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(cwd) if cwd else None)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _line1(stdout: str, stderr: str) -> str:
    text = stdout or stderr
    if not text:
        return "no output"
    return text.splitlines()[0][:180]


def _mode(path: Path) -> str:
    try:
        return oct(stat.S_IMODE(path.stat().st_mode))
    except OSError:
        return "unknown"


def _secure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


def _secure_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(content, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def detect_node_tools() -> dict[str, str | None]:
    return {
        "node": shutil.which("node"),
        "npm": shutil.which("npm"),
        "npx": shutil.which("npx"),
        "playwright": shutil.which("playwright"),
    }


def npm_playwright_version(repo_root: Path) -> tuple[bool, str]:
    rc, out, err = run(["npx", "playwright", "--version"], cwd=repo_root)
    return rc == 0, _line1(out, err)


def check_playwright_browsers(repo_root: Path) -> tuple[bool, dict[str, dict[str, object]]]:
    probe = r"""
const fs = require('fs');
const { chromium, firefox, webkit } = require('playwright');
const result = {};
for (const [name, browserType] of Object.entries({ chromium, firefox, webkit })) {
  const executable = browserType.executablePath();
  result[name] = { executable, exists: fs.existsSync(executable) };
}
console.log(JSON.stringify(result));
""".strip()
    rc, out, err = run(["node", "-e", probe], cwd=repo_root)
    if rc != 0:
        return False, {"error": {"detail": _line1(out, err)}}
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return False, {"error": {"detail": f"invalid json: {_line1(out, err)}"}}
    ok = bool(data.get("chromium", {}).get("exists"))
    return ok, data


def launch_smoke(repo_root: Path, probe_facebook: bool) -> tuple[bool, str]:
    target = "https://www.facebook.com/groups/" if probe_facebook else "about:blank"
    js = f"""
const {{ chromium }} = require('playwright');
(async() => {{
  const browser = await chromium.launch({{ headless: true }});
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto({json.dumps(target)}, {{ waitUntil: 'domcontentloaded', timeout: 45000 }});
  const payload = {{
    url: page.url(),
    title: await page.title(),
  }};
  await browser.close();
  console.log(JSON.stringify(payload));
}})().catch(err => {{
  console.error(err && err.stack ? err.stack : String(err));
  process.exit(1);
}});
""".strip()
    rc, out, err = run(["node", "-e", js], cwd=repo_root)
    if rc != 0:
        return False, _line1(out, err)
    try:
        payload = json.loads(out)
    except json.JSONDecodeError:
        return False, f"invalid json: {_line1(out, err)}"
    if probe_facebook:
        return True, f"url={payload.get('url')} ; title={payload.get('title', '')[:80]}"
    return True, f"url={payload.get('url')}"


def inspect_session_layout() -> None:
    section("Future session persistence layout")
    print_check("Session root", SESSION_ROOT.exists(), str(SESSION_ROOT))
    print_check("Persistent Chromium profile dir", PROFILE_DIR.exists() and PROFILE_DIR.is_dir(), f"{PROFILE_DIR} ; mode={_mode(PROFILE_DIR)}")
    print_check("Storage state placeholder", STORAGE_STATE_PATH.exists(), f"{STORAGE_STATE_PATH} ; mode={_mode(STORAGE_STATE_PATH)}")
    print_check("Cookie export placeholder", COOKIE_EXPORT_PATH.exists(), f"{COOKIE_EXPORT_PATH} ; mode={_mode(COOKIE_EXPORT_PATH)}")
    print_check("Metadata placeholder", METADATA_PATH.exists(), f"{METADATA_PATH} ; mode={_mode(METADATA_PATH)}")

    if STORAGE_STATE_PATH.exists():
        try:
            payload = json.loads(STORAGE_STATE_PATH.read_text(encoding="utf-8"))
            looks_valid = isinstance(payload, dict) and "cookies" in payload and "origins" in payload
            print_check("storage-state.json schema shape", looks_valid, f"keys={sorted(payload.keys())[:6]}")
        except Exception as exc:  # noqa: BLE001
            print_warn("storage-state.json not parseable yet", str(exc))


def prepare_layout() -> None:
    _secure_dir(PROFILE_DIR)
    _secure_file(STORAGE_STATE_PATH, json.dumps({"cookies": [], "origins": []}, indent=2) + "\n")
    _secure_file(COOKIE_EXPORT_PATH, "[]\n")
    _secure_file(
        METADATA_PATH,
        json.dumps(
            {
                "status": "placeholder",
                "platform": "facebook-groups",
                "login_performed": False,
                "notes": "Plug in a real session later; do not commit session files.",
                "recommended_launch": {
                    "persistent_context_dir": str(PROFILE_DIR),
                    "storage_state": str(STORAGE_STATE_PATH),
                },
            },
            indent=2,
        )
        + "\n",
    )


def recommended_commands() -> None:
    section("Recommended commands")
    print(f"  Prepare local session layout: python scripts/facebook-groups-doctor.py --prepare")
    print(f"  Local browser/session smoke test: python scripts/facebook-groups-doctor.py")
    print(f"  Optional public Facebook probe (no login): python scripts/facebook-groups-doctor.py --probe-facebook")
    print("  Install Chromium only if missing: npx playwright install chromium")
    print("  Later, plug a real session into either the persistent profile dir or storage-state.json")


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local Facebook Groups browser/session doctor")
    parser.add_argument("--prepare", action="store_true", help="Create local directories/placeholders for future session persistence")
    parser.add_argument("--probe-facebook", action="store_true", help="Also open https://www.facebook.com/groups/ without logging in")
    args = parser.parse_args(list(argv) if argv is not None else None)

    repo_root = Path(__file__).resolve().parent.parent

    print("Facebook Groups doctor")
    print(f"Hermes home: {DISPLAY_HOME}")
    print("Login/auth flow: disabled by design")

    if args.prepare:
        prepare_layout()

    section("Runtime detection")
    commands = detect_node_tools()
    required_ok = True
    for name, path in commands.items():
        found = path is not None
        if name in {"node", "npm", "npx"}:
            required_ok = required_ok and found
        print_check(name, found, path or "not found")

    if not required_ok:
        print("\nMissing required Node runtime pieces. Install Node 18+ with npm/npx first.")
        return 1

    version_ok, version_detail = npm_playwright_version(repo_root)
    print_check("npx playwright --version", version_ok, version_detail)
    if not version_ok:
        print_warn("Playwright package is missing or broken", "Install repo Node deps before using browser automation")
        return 1

    section("Browser availability")
    browsers_ok, browser_data = check_playwright_browsers(repo_root)
    if "error" in browser_data:
        print_check("Playwright browser probe", False, str(browser_data["error"]))
        return 1

    for name in ("chromium", "firefox", "webkit"):
        entry = browser_data.get(name, {})
        exists = bool(entry.get("exists"))
        detail = str(entry.get("executable", "unknown"))
        if name == "chromium":
            print_check(f"{name} executable present", exists, detail)
        elif exists:
            print_check(f"{name} executable present", True, detail)
        else:
            print_warn(f"{name} executable not installed", detail)

    smoke_ok, smoke_detail = launch_smoke(repo_root, probe_facebook=False)
    print_check("Chromium launch smoke test", smoke_ok, smoke_detail)

    if args.probe_facebook:
        probe_ok, probe_detail = launch_smoke(repo_root, probe_facebook=True)
        print_check("Public Facebook Groups navigation", probe_ok, probe_detail)
    else:
        print_warn("Public Facebook Groups navigation skipped", "pass --probe-facebook to test unauthenticated page load")

    inspect_session_layout()

    section("Checklist")
    print_check("No Facebook login performed", True)
    print_check("Node runtime ready", True)
    print_check("Playwright CLI ready", version_ok)
    print_check("Chromium binary ready", bool(browser_data.get("chromium", {}).get("exists")))
    print_check("Future session path reserved", SESSION_ROOT.exists(), str(SESSION_ROOT))
    print_check("Future storageState target reserved", STORAGE_STATE_PATH.exists(), str(STORAGE_STATE_PATH))
    print_check("Future persistent profile dir reserved", PROFILE_DIR.exists(), str(PROFILE_DIR))

    recommended_commands()

    return 0 if smoke_ok and bool(browser_data.get("chromium", {}).get("exists")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
