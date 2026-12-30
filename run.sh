#!/usr/bin/env bash
# Start SysVision on Linux (Ubuntu, Debian, Fedora...).
# First run creates a private Python environment and installs psutil.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "First start: setting things up (one time only)..."
  python3 -m venv .venv
  ./.venv/bin/python -m pip install --quiet --upgrade pip
  ./.venv/bin/python -m pip install --quiet -r requirements.txt
fi
exec ./.venv/bin/python -m sysvision "$@"
