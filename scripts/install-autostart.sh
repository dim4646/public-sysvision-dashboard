#!/usr/bin/env bash
# Make SysVision start by itself every time you log in to Linux (Ubuntu and others).
#
#   ./scripts/install-autostart.sh                 start in the background at every login
#   ./scripts/install-autostart.sh --open-browser  also open the dashboard window at every login
#
# Nothing needs administrator (sudo) rights: everything is installed for your user only.
# To remove it again: ./scripts/uninstall-autostart.sh
set -euo pipefail

OPEN_BROWSER=0
[ "${1:-}" = "--open-browser" ] && OPEN_BROWSER=1

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT=8765
URL="http://127.0.0.1:${PORT}/"
SERVICE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"

echo "Installing SysVision from: $APP_DIR"

# 1. Private Python environment with psutil (one time only).
if [ ! -x "$APP_DIR/.venv/bin/python" ]; then
  echo "Setting up Python (one time only)..."
  if ! python3 -m venv "$APP_DIR/.venv"; then
    echo "Python 'venv' is missing. Install it with:  sudo apt install python3-venv"
    exit 1
  fi
  "$APP_DIR/.venv/bin/python" -m pip install --quiet --upgrade pip
  "$APP_DIR/.venv/bin/python" -m pip install --quiet -r "$APP_DIR/requirements.txt"
fi

# 2. Background service that starts at login and restarts if it ever stops.
mkdir -p "$SERVICE_DIR"
cat > "$SERVICE_DIR/sysvision.service" <<UNIT
[Unit]
Description=SysVision live computer dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python -m sysvision --no-browser --port $PORT
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
UNIT

systemctl --user daemon-reload
systemctl --user enable --now sysvision.service

# 3. "SysVision" icon in the applications menu. One click opens the dashboard,
#    and starts SysVision first if it is not running (for example after Quit).
OPENER="$APP_DIR/scripts/open-sysvision.sh"
chmod +x "$OPENER"
mkdir -p "$APPS_DIR"
cat > "$APPS_DIR/sysvision.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=SysVision
Comment=Live dashboard of this computer
Exec="$OPENER"
Icon=utilities-system-monitor
Terminal=false
Categories=System;Monitor;
DESK

# 4. Optional: open the dashboard window at every login.
if [ "$OPEN_BROWSER" = "1" ]; then
  mkdir -p "$AUTOSTART_DIR"
  cat > "$AUTOSTART_DIR/sysvision-open.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=SysVision (open at login)
Exec="$OPENER"
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=8
DESK
fi
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" 2>/dev/null || true

sleep 2
if systemctl --user is-active --quiet sysvision.service; then
  echo
  echo "Done. SysVision is running and will start by itself every time you log in."
  echo "Click the SysVision icon in the applications menu to open the dashboard (or go to: $URL)."
else
  echo "The service did not start. See the reason with:  journalctl --user -u sysvision -n 30"
  exit 1
fi
