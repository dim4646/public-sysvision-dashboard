"""Settings for SysVision: alerts, Telegram and history.

Settings are read from a file called config.json. SysVision looks for it in:

  1. the path in the SYSVISION_CONFIG environment variable, if set
  2. config.json in the project folder (next to README.md)
  3. ~/.config/sysvision/config.json            (Linux)
     %APPDATA%\\SysVision\\config.json            (Windows)

Copy config.example.json to config.json and fill it in. config.json is listed in
.gitignore, so your Telegram token is never uploaded to GitHub.

The Telegram details can also come from environment variables:
SYSVISION_TELEGRAM_TOKEN and SYSVISION_TELEGRAM_CHAT_ID.
"""

from __future__ import annotations

import copy
import json
import os
import sys

FROZEN = bool(getattr(sys, "frozen", False))  # True in the Windows installer version
PROJECT_DIR = (os.path.dirname(sys.executable) if FROZEN
               else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DEFAULTS: dict = {
    "telegram": {
        "bot_token": "",
        "chat_id": "",
    },
    "alerts": {
        "enabled": True,
        "cpu_temp_c": 85,          # processor hotter than this
        "gpu_temp_c": 85,          # graphics card hotter than this
        "disk_percent": 90,        # any drive fuller than this
        "memory_percent": 90,      # memory fuller than this
        "cpu_percent": 95,         # processor busier than this ...
        "cpu_minutes": 5,          # ... for this many minutes in a row
        "battery_percent": 15,     # battery lower than this (when not charging)
        "repeat_minutes": 60,      # wait this long before repeating the same alert
        "notify_recovery": True,   # send a message when things are back to normal
    },
    "history": {
        "enabled": True,
        "days": 7,                 # how long to keep history
        "interval_seconds": 60,    # how often to save a reading
    },
    "updates": {
        "check": True,             # look for a new version on GitHub once a day
    },
    "network": {
        "public_ip": True,         # ask a public service for this computer's internet address
    },
}


def user_config_dir() -> str:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "SysVision")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "sysvision")


def user_data_dir() -> str:
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "SysVision")
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "sysvision")


def config_path() -> str | None:
    candidates = [
        os.environ.get("SYSVISION_CONFIG"),
        os.path.join(PROJECT_DIR, "config.json"),
        os.path.join(user_config_dir(), "config.json"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def _merge(base: dict, extra: dict) -> dict:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        elif key in base:
            base[key] = value
    return base


def load() -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    path = config_path()
    error = None
    if path:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                _merge(cfg, json.load(fh))
        except (OSError, ValueError) as exc:
            error = f"Could not read {path}: {exc}"
    token = os.environ.get("SYSVISION_TELEGRAM_TOKEN")
    chat = os.environ.get("SYSVISION_TELEGRAM_CHAT_ID")
    if token:
        cfg["telegram"]["bot_token"] = token
    if chat:
        cfg["telegram"]["chat_id"] = chat
    cfg["_path"] = path
    cfg["_error"] = error
    return cfg
