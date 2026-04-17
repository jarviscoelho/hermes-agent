#!/usr/bin/env python3
"""X/Twitter CLI doctor — local smoke checks and config discovery.

This script is intentionally low-risk:
- no writes
- no credential values printed
- no network calls unless --online-auth is passed

It detects whether `x-cli` and/or `twitter` are installed, runs auth-free help/version
smoke tests, and reports the common config/env locations used by the two CLIs.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable

REQUIRED_VARS = [
    "X_API_KEY",
    "X_API_SECRET",
    "X_BEARER_TOKEN",
    "X_ACCESS_TOKEN",
    "X_ACCESS_TOKEN_SECRET",
]

HOME = Path.home()
HERMES_HOME = Path(os.getenv("HERMES_HOME", HOME / ".hermes"))
COMMON_CONFIGS = {
    "x-cli env": HOME / ".config" / "x-cli" / ".env",
    "twitter-cli env": HOME / ".config" / "twitter-cli" / "env",
    "Hermes env": HERMES_HOME / ".env",
}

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


def run(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def read_key_presence(path: Path) -> set[str]:
    found: set[str] = set()
    if not path.exists() or not path.is_file():
        return found
    try:
        for line in path.read_text(errors="ignore").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key = stripped.split("=", 1)[0].strip()
            if key in REQUIRED_VARS:
                found.add(key)
    except Exception:
        return found
    return found


def detect_commands() -> dict[str, str | None]:
    return {name: shutil.which(name) for name in ("x-cli", "twitter")}


def check_auth_free_smoke(name: str, path: str) -> None:
    section(f"Smoke tests: {name}")
    print_check("Found on PATH", True, path)

    tests: list[tuple[str, list[str], bool]] = [
        ("--help", [name, "--help"], True),
    ]

    if name == "x-cli":
        tests.extend(
            [
                ("tweet --help", [name, "tweet", "--help"], True),
                ("user --help", [name, "user", "--help"], True),
                (
                    "missing-credentials failure is explicit",
                    [name, "tweet", "get", "1234567890"],
                    False,
                ),
            ]
        )
    elif name == "twitter":
        tests.extend(
            [
                ("status --help", [name, "status", "--help"], True),
                ("user --help", [name, "user", "--help"], True),
                ("--version", [name, "--version"], True),
            ]
        )

    clean_env = os.environ.copy()
    for key in REQUIRED_VARS:
        clean_env.pop(key, None)

    for label, cmd, expect_zero in tests:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=clean_env)
        ok = proc.returncode == 0 if expect_zero else proc.returncode != 0
        detail = (proc.stdout or proc.stderr).splitlines()[0] if (proc.stdout or proc.stderr) else "no output"
        print_check(label, ok, detail[:140])


def check_config_locations() -> None:
    section("Config / env discovery")
    for label, path in COMMON_CONFIGS.items():
        exists = path.exists()
        detail_bits = [str(path)]
        if exists:
            if path.is_symlink():
                detail_bits.append(f"symlink->{path.resolve()}")
            found = read_key_presence(path)
            detail_bits.append(f"x-vars={len(found)}/{len(REQUIRED_VARS)}")
            missing = [k for k in REQUIRED_VARS if k not in found]
            if missing:
                detail_bits.append("missing=" + ",".join(missing))
        print_check(label, exists, " ; ".join(detail_bits))

    shell_found = [k for k in REQUIRED_VARS if os.getenv(k)]
    print_check(
        "Current shell has X vars",
        bool(shell_found),
        f"present={len(shell_found)}/{len(REQUIRED_VARS)}" + (f" ({','.join(shell_found)})" if shell_found else ""),
    )


def check_online_auth(commands: dict[str, str | None]) -> None:
    section("Optional online/auth probes")
    if commands.get("x-cli"):
        print_warn("x-cli online check skipped by default", "upstream x-cli has no auth-free status command")
    if commands.get("twitter"):
        rc, out, err = run(["twitter", "status"])
        detail = (out or err).splitlines()[0] if (out or err) else "no output"
        print_check("twitter status", rc == 0, detail[:140])


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local X/Twitter CLI doctor")
    parser.add_argument(
        "--online-auth",
        action="store_true",
        help="Run optional network/auth probes (currently only `twitter status` when available)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("X/Twitter CLI doctor")
    print(f"Hermes home: {HERMES_HOME}")

    commands = detect_commands()
    section("CLI detection")
    found_any = False
    for name, path in commands.items():
        found = path is not None
        found_any = found_any or found
        print_check(name, found, path or "not found")

    if not found_any:
        print("\nNo supported CLI found. Install upstream x-cli with:")
        print("  uv tool install git+https://github.com/Infatoshi/x-cli.git")
        return 1

    for name, path in commands.items():
        if path:
            check_auth_free_smoke(name, path)

    check_config_locations()

    section("Recommended commands")
    print("  Canonical upstream skill command: x-cli")
    print("  Runtime fallback often seen in older setups: twitter")
    print("  Install upstream x-cli: uv tool install git+https://github.com/Infatoshi/x-cli.git")
    print("  Local smoke test: python scripts/x-twitter-cli-doctor.py")
    print("  Optional auth probe: python scripts/x-twitter-cli-doctor.py --online-auth")

    if args.online_auth:
        check_online_auth(commands)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
