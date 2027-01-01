#!/usr/bin/env bash
# Open the SysVision dashboard in your browser.
# This is what the SysVision icon in the applications menu runs:
#   - if SysVision is already running, it just opens the dashboard;
#   - if not, it starts SysVision first, waits until it answers, then opens it.
# What happened is written to ~/.local/state/sysvision/open.log
set -uo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${SYSVISION_PORT:-8765}"
URL="http://127.0.0.1:${PORT}/"
LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/sysvision"
LOG="$LOG_DIR/open.log"
mkdir -p "$LOG_DIR"
# Keep the log small.
[ -f "$LOG" ] && [ "$(wc -c <"$LOG")" -gt 100000 ] && tail -n 200 "$LOG" >"$LOG.tmp" && mv "$LOG.tmp" "$LOG"
log() { echo "$(date '+%F %T') $*" >>"$LOG"; }

PY="$APP_DIR/.venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3 || true)"

# Does SysVision answer on its port?
is_running() {
  if [ -n "$PY" ]; then
    "$PY" - "$PORT" <<'PYCODE' 2>/dev/null
import json, sys, urllib.request
port = sys.argv[1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    with opener.open(f"http://127.0.0.1:{port}/api/info", timeout=1.5) as r:
        sys.exit(0 if "cpu_model" in json.loads(r.read().decode()) else 1)
except Exception:
    sys.exit(1)
PYCODE
  else
    (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null
  fi
}

tell_user() {
  log "$1"
  command -v notify-send >/dev/null 2>&1 && notify-send -i utilities-system-monitor "SysVision" "$1" || true
}

open_browser() {
  local opener
  for opener in xdg-open gio sensible-browser x-www-browser firefox google-chrome chromium; do
    command -v "$opener" >/dev/null 2>&1 || continue
    if [ "$opener" = gio ]; then
      gio open "$URL" >>"$LOG" 2>&1 && { log "opened with gio"; return 0; }
    else
      "$opener" "$URL" >>"$LOG" 2>&1 && { log "opened with $opener"; return 0; }
    fi
  done
  if [ -n "$PY" ] && "$PY" -c "import sys, webbrowser; sys.exit(0 if webbrowser.open(sys.argv[1]) else 1)" "$URL" >>"$LOG" 2>&1; then
    log "opened with Python webbrowser"
    return 0
  fi
  return 1
}

log "icon clicked"
if is_running; then
  log "SysVision is already running"
else
  log "SysVision is not running, starting it"
  if systemctl --user cat sysvision.service >/dev/null 2>&1; then
    systemctl --user start sysvision.service >>"$LOG" 2>&1
  elif [ -x "$APP_DIR/.venv/bin/python" ]; then
    (cd "$APP_DIR" && nohup "$APP_DIR/.venv/bin/python" -m sysvision --no-browser --port "$PORT" \
      >>"$LOG" 2>&1 &)
  else
    tell_user "SysVision is not set up yet. In its folder, run: ./run.sh"
    exit 1
  fi
  for _ in $(seq 1 40); do   # wait up to 20 seconds
    is_running && break
    sleep 0.5
  done
  if ! is_running; then
    tell_user "SysVision did not start. See why with: journalctl --user -u sysvision -n 30"
    exit 1
  fi
  log "SysVision started"
fi

if ! open_browser; then
  tell_user "SysVision is running. Open this address in your browser: $URL"
  exit 1
fi
