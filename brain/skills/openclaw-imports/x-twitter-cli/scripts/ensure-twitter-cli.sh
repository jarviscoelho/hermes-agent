#!/usr/bin/env bash
set -euo pipefail

STATE_DIR="${X_TWITTER_CLI_STATE_DIR:-/root/.openclaw/workspace/state/x-twitter-cli}"
STATE_FILE="$STATE_DIR/update-check.json"
WRAPPER_BIN="/root/.local/bin/twitter"
VENV_DIR="/opt/twitter-cli"
VENV_PY="$VENV_DIR/bin/python"
VENV_BIN="$VENV_DIR/bin/twitter"
CHECK_HOURS="${X_TWITTER_CLI_CHECK_HOURS:-24}"
AUTO_UPDATE="${X_TWITTER_CLI_AUTO_UPDATE:-1}"

mkdir -p "$STATE_DIR"

json_escape() {
  python3 - "$1" <<'PY'
import json, sys
print(json.dumps(sys.argv[1]))
PY
}

have_cmd() {
  command -v "$1" >/dev/null 2>&1
}

current_epoch() {
  date -u +%s
}

last_checked_epoch() {
  if [[ -f "$STATE_FILE" ]]; then
    python3 - "$STATE_FILE" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
try:
    data = json.loads(p.read_text())
    print(int(data.get("last_checked_epoch", 0)))
except Exception:
    print(0)
PY
  else
    echo 0
  fi
}

write_state() {
  local installed="$1"
  local latest="$2"
  local updated="$3"
  local checked_epoch
  checked_epoch="$(current_epoch)"
  python3 - "$STATE_FILE" "$checked_epoch" "$installed" "$latest" "$updated" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
obj = {
    "last_checked_epoch": int(sys.argv[2]),
    "installed": sys.argv[3],
    "latest": sys.argv[4],
    "updated": sys.argv[5] == "1",
}
p.write_text(json.dumps(obj, indent=2) + "\n")
PY
}

installed_version() {
  if [[ -x "$VENV_PY" ]]; then
    "$VENV_PY" -m pip show twitter-cli 2>/dev/null | awk -F': ' '/^Version:/{print $2; exit}'
  elif have_cmd twitter; then
    twitter --version 2>/dev/null | awk '{print $NF}'
  fi
}

latest_version() {
  "$VENV_PY" -m pip index versions twitter-cli 2>/dev/null | awk '/LATEST:/{print $2; exit}'
}

ensure_installed() {
  [[ -x "$WRAPPER_BIN" ]] || { echo "twitter wrapper missing: $WRAPPER_BIN" >&2; exit 1; }
  [[ -x "$VENV_BIN" ]] || { echo "twitter venv binary missing: $VENV_BIN" >&2; exit 1; }
  [[ -x "$VENV_PY" ]] || { echo "twitter venv python missing: $VENV_PY" >&2; exit 1; }
}

patch_search_runtime() {
  local patch_script="/root/.openclaw/workspace/skills/x-twitter-cli/scripts/patch-twitter-cli-search.py"
  if [[ -f "$patch_script" ]]; then
    python3 "$patch_script" >/dev/null
  fi
}

check_and_update() {
  ensure_installed
  local installed latest now last max_age updated=0
  installed="$(installed_version)"
  now="$(current_epoch)"
  last="$(last_checked_epoch)"
  max_age="$(( CHECK_HOURS * 3600 ))"

  if (( now - last < max_age )); then
    latest="$(python3 - "$STATE_FILE" "$installed" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
installed = sys.argv[2]
try:
    data = json.loads(p.read_text())
    print(data.get('latest') or installed)
except Exception:
    print(installed)
PY
)"
    patch_search_runtime
    printf '{\n  "ok": true,\n  "installed": %s,\n  "latest": %s,\n  "updated": false,\n  "checked_now": false\n}\n' "$(json_escape "$installed")" "$(json_escape "$latest")"
    return 0
  fi

  latest="$(latest_version)"
  if [[ -n "$latest" && "$installed" != "$latest" && "$AUTO_UPDATE" == "1" ]]; then
    "$VENV_PY" -m pip install -U twitter-cli >/dev/null
    installed="$(installed_version)"
    updated=1
  fi

  patch_search_runtime
  write_state "$installed" "$latest" "$updated"
  printf '{\n  "ok": true,\n  "installed": %s,\n  "latest": %s,\n  "updated": %s,\n  "checked_now": true\n}\n' "$(json_escape "$installed")" "$(json_escape "$latest")" "$( [[ "$updated" == "1" ]] && echo true || echo false )"
}

status() {
  ensure_installed
  local installed
  installed="$(installed_version)"
  printf '{\n  "ok": true,\n  "wrapper": %s,\n  "venv": %s,\n  "installed": %s\n}\n' \
    "$(json_escape "$WRAPPER_BIN")" \
    "$(json_escape "$VENV_DIR")" \
    "$(json_escape "$installed")"
}

case "${1:-ensure}" in
  ensure)
    check_and_update
    ;;
  status)
    status
    ;;
  *)
    echo "usage: $0 [ensure|status]" >&2
    exit 2
    ;;
esac
