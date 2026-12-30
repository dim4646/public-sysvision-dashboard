#!/usr/bin/env bash
# Stop SysVision from starting by itself, and remove its menu icon.
# Your copy of the program is not deleted.
set -uo pipefail
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
systemctl --user disable --now sysvision.service 2>/dev/null
rm -f "$CONFIG/systemd/user/sysvision.service" \
      "$DATA/applications/sysvision.desktop" \
      "$CONFIG/autostart/sysvision-open.desktop"
systemctl --user daemon-reload 2>/dev/null
echo "SysVision will no longer start by itself."
