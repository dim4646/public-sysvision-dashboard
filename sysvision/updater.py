"""Checks GitHub for a newer SysVision and installs it when the user clicks Update.

SysVision never updates by itself: it only shows a banner with an Update button.
- If SysVision was installed with `git clone`, the update runs `git pull`.
- Otherwise (for example a ZIP download) it downloads the new release from GitHub
  and copies the new files over the old ones. Your config.json is kept.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

from . import __version__
from .config import PROJECT_DIR

REPO = "dim4646/public-sysvision-dashboard"
RELEASES_URL = f"https://github.com/{REPO}/releases"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
API_TAGS = f"https://api.github.com/repos/{REPO}/tags?per_page=20"
KEEP = {"config.json", ".venv", "venv", ".git"}  # never overwritten by an update
_NO_WINDOW = 0x08000000 if sys.platform.startswith("win") else 0


def parse_version(text: str) -> tuple[int, ...]:
    text = text.strip().lstrip("vV")
    parts = []
    for p in text.split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def _get_json(url: str, timeout: float = 10):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"SysVision/{__version__}",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def install_method() -> str:
    if os.path.isdir(os.path.join(PROJECT_DIR, ".git")) and shutil.which("git"):
        return "git"
    return "download"


class Updater:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.state = {
            "enabled": enabled,
            "current": __version__,
            "latest": None,
            "available": False,
            "notes": "",
            "url": RELEASES_URL,
            "method": install_method(),
            "checked_at": None,
            "error": None,
            "updating": False,
        }
        self._zip_url = None
        self._lock = threading.Lock()

    def check(self) -> dict:
        if not self.enabled:
            return self.state
        try:
            try:
                rel = _get_json(API_LATEST)
                tag, notes = rel.get("tag_name", ""), rel.get("body") or ""
                url, zip_url = rel.get("html_url") or RELEASES_URL, rel.get("zipball_url")
            except Exception:  # no releases yet: fall back to tags
                tags = _get_json(API_TAGS)
                tags.sort(key=lambda t: parse_version(t["name"]), reverse=True)
                if not tags:
                    raise RuntimeError("No versions published yet")
                tag, notes, url, zip_url = tags[0]["name"], "", RELEASES_URL, tags[0].get("zipball_url")
            self._zip_url = zip_url
            self.state.update({
                "latest": tag.lstrip("vV"),
                "available": parse_version(tag) > parse_version(__version__),
                "notes": notes[:2000],
                "url": url,
                "error": None,
            })
        except Exception as exc:  # noqa: BLE001 - offline is normal
            self.state["error"] = f"Could not check for updates: {exc}"
        self.state["checked_at"] = time.time()
        return self.state

    def loop(self, every_hours: float = 24) -> None:
        time.sleep(5)
        while True:
            self.check()
            time.sleep(every_hours * 3600)

    # ---- installing ----

    def _git_pull(self) -> None:
        out = subprocess.run(["git", "-C", PROJECT_DIR, "pull", "--ff-only"],
                             capture_output=True, text=True, timeout=180, creationflags=_NO_WINDOW)
        if out.returncode != 0:
            raise RuntimeError((out.stderr or out.stdout).strip() or "git pull failed")

    def _download(self) -> None:
        if not self._zip_url:
            raise RuntimeError("No download address found")
        req = urllib.request.Request(self._zip_url, headers={"User-Agent": f"SysVision/{__version__}"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                for member in zf.namelist():
                    target = os.path.realpath(os.path.join(tmp, member))
                    if not target.startswith(os.path.realpath(tmp) + os.sep):
                        raise RuntimeError("Unsafe file in the download")
                zf.extractall(tmp)
            roots = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
            if len(roots) != 1 or not os.path.isdir(os.path.join(tmp, roots[0], "sysvision")):
                raise RuntimeError("The download does not look like SysVision")
            src = os.path.join(tmp, roots[0])
            for name in os.listdir(src):
                if name in KEEP:
                    continue
                s, d = os.path.join(src, name), os.path.join(PROJECT_DIR, name)
                if os.path.isdir(s):
                    shutil.copytree(s, d, dirs_exist_ok=True)
                else:
                    shutil.copy2(s, d)

    def apply(self) -> None:
        """Install the new version, then restart SysVision. Runs in a background thread."""
        with self._lock:
            if self.state["updating"]:
                return
            self.state["updating"] = True
        try:
            if install_method() == "git":
                self._git_pull()
            else:
                self._download()
            req = os.path.join(PROJECT_DIR, "requirements.txt")
            if os.path.isfile(req):
                subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-r", req],
                               capture_output=True, timeout=600, creationflags=_NO_WINDOW)
        except Exception as exc:  # noqa: BLE001
            self.state["error"] = f"Update failed: {exc}"
            self.state["updating"] = False
            return
        restart()


def restart() -> None:
    """Start SysVision again with the same options, then stop this copy."""
    args = [a for a in sys.argv[1:] if a != "--test-telegram"]
    if "--no-browser" not in args:
        args.append("--no-browser")  # the page that asked reloads by itself
    time.sleep(1)
    os.chdir(PROJECT_DIR)
    if sys.platform.startswith("win"):
        subprocess.Popen([sys.executable, "-m", "sysvision", *args], cwd=PROJECT_DIR,
                         creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        os._exit(0)
    else:
        os.execv(sys.executable, [sys.executable, "-m", "sysvision", *args])
