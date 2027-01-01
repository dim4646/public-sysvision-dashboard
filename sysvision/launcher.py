"""Keeps the SysVision icon up to date after an update.

Older versions made an icon that only opened the web address, so it did nothing when
SysVision was stopped. When SysVision starts, it checks the icon it made earlier and,
if it is the old kind, replaces it with one that starts SysVision first when needed.
It only touches icons that SysVision itself created; it never adds new ones.
"""

from __future__ import annotations

import os
import subprocess
import sys

from .config import FROZEN, PROJECT_DIR


def _linux() -> list[str]:
    changed = []
    opener = os.path.join(PROJECT_DIR, "scripts", "open-sysvision.sh")
    if not os.path.isfile(opener):
        return changed
    try:
        os.chmod(opener, 0o755)
    except OSError:
        pass
    data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    conf = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    files = {
        os.path.join(data, "applications", "sysvision.desktop"): (
            "[Desktop Entry]\nType=Application\nName=SysVision\n"
            "Comment=Live dashboard of this computer\n"
            f'Exec="{opener}"\nIcon=utilities-system-monitor\nTerminal=false\n'
            "Categories=System;Monitor;\n"),
        os.path.join(conf, "autostart", "sysvision-open.desktop"): (
            "[Desktop Entry]\nType=Application\nName=SysVision (open at login)\n"
            f'Exec="{opener}"\nTerminal=false\nX-GNOME-Autostart-enabled=true\n'
            "X-GNOME-Autostart-Delay=8\n"),
    }
    for path, content in files.items():
        try:
            with open(path, encoding="utf-8") as fh:
                old = fh.read()
        except OSError:
            continue  # not installed: leave it alone
        if old == content:
            continue
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        changed.append(path)
    return changed


def _windows() -> list[str]:
    """Code version on Windows: swap the old desktop web link for a real shortcut."""
    pythonw = os.path.join(PROJECT_DIR, ".venv", "Scripts", "pythonw.exe")
    if not os.path.isfile(pythonw):
        return []
    quote = lambda s: s.replace("'", "''")  # noqa: E731 - PowerShell single quotes
    script = (
        "$d=[Environment]::GetFolderPath('Desktop'); $u=Join-Path $d 'SysVision.url'; "
        "if ((Test-Path $u) -and ((Get-Content $u -Raw) -match '127\\.0\\.0\\.1:8765')) { "
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'SysVision.lnk')); "
        f"$s.TargetPath='{quote(pythonw)}'; $s.Arguments='-m sysvision'; "
        f"$s.WorkingDirectory='{quote(PROJECT_DIR)}'; "
        "$s.IconLocation=\"$env:SystemRoot\\System32\\perfmon.exe,0\"; "
        "$s.Description='Open the SysVision dashboard'; $s.Save(); Remove-Item $u; 'changed' }"
    )
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                         capture_output=True, text=True, timeout=30, creationflags=0x08000000)
    return ["Desktop\\SysVision.lnk"] if "changed" in (out.stdout or "") else []


def refresh() -> list[str]:
    """Update the SysVision icon if it is an old one. Never raises."""
    if FROZEN:
        return []  # the Windows installer makes its own shortcuts
    try:
        if sys.platform.startswith("linux"):
            return _linux()
        if sys.platform.startswith("win"):
            return _windows()
    except Exception as exc:  # noqa: BLE001 - the icon is a nice-to-have
        print(f"Could not update the SysVision icon: {exc}")
    return []
