"""A tiny local web server that shows the dashboard in your browser.

It only listens on this computer (127.0.0.1), so nobody else on the network
can see your information.
"""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import config as config_mod
from .alerts import AlertWatcher
from . import __version__
from .collector import Collector
from .diskhealth import DiskHealth
from .firewall import PortBlocker, annotate
from .history import History
from .netinfo import NetInfo
from .ports import PortWatcher
from . import launcher
from .traffic import Traffic
from .updater import Updater

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class _State:
    collector: Collector | None = None
    lock = threading.Lock()
    last: dict | None = None
    last_time = 0.0
    history: History | None = None
    watcher: AlertWatcher | None = None
    updater: Updater | None = None
    ports = PortWatcher()
    blocker = PortBlocker()
    netinfo = NetInfo()
    disk_health = DiskHealth()
    traffic = Traffic()
    # Secret for actions that change things (the Update button). Only pages served by
    # SysVision itself can read it, so other websites cannot press the button for you.
    token = secrets.token_urlsafe(24)


def _snapshot() -> dict:
    with _State.lock:
        # Several browser tabs share one reading per second.
        if _State.last is None or time.time() - _State.last_time > 0.9:
            _State.last = _State.collector.snapshot()
            _State.last_time = time.time()
        return _State.last


class Handler(BaseHTTPRequestHandler):
    server_version = "SysVision/1.0"

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _local_host(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return host in ("127.0.0.1", "localhost", "::1")

    def do_POST(self):  # noqa: N802
        if not self._local_host() or self.headers.get("X-SysVision-Token") != _State.token:
            return self._send(403, b"Forbidden", "text/plain")
        if urlparse(self.path).path == "/api/update/apply":
            upd = _State.updater
            # The last daily check may be older than the newest release: look again.
            if not upd.state["updating"] and not upd.state.get("available"):
                upd.check()
            if not upd.state["updating"] and not upd.state.get("available"):
                return self._send(409, b'{"error": "No update available"}', "application/json")
            threading.Thread(target=_State.updater.apply, daemon=True).start()
            return self._send(202, b'{"started": true}', "application/json")
        if urlparse(self.path).path in ("/api/ports/block", "/api/ports/reopen"):
            try:
                size = int(self.headers.get("Content-Length") or 0)
                ask = json.loads(self.rfile.read(size)) if 0 < size <= 1000 else None
            except ValueError:
                ask = None
            if not isinstance(ask, dict):
                return self._send(400, b'{"error": "Bad request"}', "application/json")
            code, answer = _State.blocker.request(
                urlparse(self.path).path.rsplit("/", 1)[-1], ask.get("protocol"), ask.get("port"),
                ask.get("confirmed"), annotate(_State.ports.get(fresh=True)))
            return self._send(code, json.dumps(answer).encode(), "application/json")
        if urlparse(self.path).path == "/api/quit":
            self._send(200, b'{"stopping": true}', "application/json")
            # Exit code 0 means "stopped on purpose": the Linux service does not restart it.
            threading.Timer(0.5, lambda: os._exit(0)).start()
            return None
        if urlparse(self.path).path == "/api/update/check":
            body = json.dumps(_State.updater.check(), default=str).encode()
            return self._send(200, body, "application/json")
        return self._send(404, b"Not found", "text/plain")

    def do_GET(self):  # noqa: N802
        if not self._local_host():
            return self._send(403, b"Open SysVision at http://127.0.0.1", "text/plain")
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/history":
            if not _State.history:
                return self._send(200, b'{"disabled": true, "rows": []}', "application/json")
            try:
                hours = float(parse_qs(parsed.query).get("hours", ["24"])[0])
            except ValueError:
                hours = 24.0
            hours = max(0.25, min(hours, _State.history.days * 24))
            body = json.dumps(_State.history.query(hours)).encode()
            return self._send(200, body, "application/json")
        if path == "/api/alerts":
            body = json.dumps(_State.watcher.status(), default=str).encode()
            return self._send(200, body, "application/json")
        if path == "/api/ports":
            fresh = parse_qs(parsed.query).get("fresh", ["0"])[0] == "1"
            data = annotate(_State.ports.get(fresh=fresh))
            data["job"] = _State.blocker.job
            body = json.dumps(data, default=str).encode()
            return self._send(200, body, "application/json")
        if path == "/api/ports/job":
            return self._send(200, json.dumps(_State.blocker.job).encode(), "application/json")
        if path in ("/api/ip", "/api/disk-health", "/api/traffic"):
            source = {"/api/ip": _State.netinfo, "/api/disk-health": _State.disk_health,
                      "/api/traffic": _State.traffic}[path]
            return self._send(200, json.dumps(source.get()).encode(), "application/json")
        if path == "/api/update":
            body = json.dumps(_State.updater.state, default=str).encode()
            return self._send(200, body, "application/json")
        if path == "/api/info":
            info = dict(_State.collector.static)
            info["version"] = __version__
            info["token"] = _State.token
            body = json.dumps(info, default=str).encode()
            return self._send(200, body, "application/json")
        if path == "/api/live":
            body = json.dumps(_snapshot(), default=str).encode()
            return self._send(200, body, "application/json")

        if path in ("", "/"):
            path = "/index.html"
        safe = os.path.normpath(path.lstrip("/"))
        if safe.startswith("..") or os.path.isabs(safe):
            return self._send(404, b"Not found", "text/plain")
        full = os.path.join(STATIC_DIR, safe)
        if not os.path.isfile(full):
            return self._send(404, b"Not found", "text/plain")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as fh:
            return self._send(200, fh.read(), ctype)


def _monitor_loop(interval: float) -> None:
    """Runs in the background: saves history and checks alerts, even with no browser open."""
    while True:
        try:
            snap = _snapshot()
            if _State.history:
                _State.history.add(snap, interval)
            _State.watcher.check(snap)
        except Exception as exc:  # noqa: BLE001 - keep monitoring whatever happens
            print(f"Monitor error: {exc}")
        time.sleep(10)


def make_server(host: str = "127.0.0.1", port: int = 8765, history: bool = True) -> ThreadingHTTPServer:
    _State.collector = Collector()
    cfg = config_mod.load()
    if cfg.get("_error"):
        print(cfg["_error"])
    if history and cfg["history"].get("enabled", True):
        try:
            _State.history = History(days=cfg["history"]["days"])
        except Exception as exc:  # noqa: BLE001
            print(f"History is off: {exc}")
    _State.watcher = AlertWatcher(cfg, _State.history)
    interval = max(10, int(cfg["history"].get("interval_seconds", 60)))
    threading.Thread(target=_monitor_loop, args=(interval,), daemon=True).start()
    # After an update, swap an old SysVision icon for the new one (only if it exists).
    threading.Thread(target=launcher.refresh, daemon=True).start()
    _State.netinfo = NetInfo(public=bool(cfg["network"].get("public_ip", True)))
    _State.updater = Updater(enabled=bool(cfg["updates"].get("check", True)))
    if _State.updater.enabled:
        threading.Thread(target=_State.updater.loop, daemon=True).start()
    last_error = None
    # After an update the old copy may need a moment to free the port, so wait for it.
    for _ in range(10):
        try:
            return ThreadingHTTPServer((host, port), Handler)
        except OSError as exc:
            last_error = exc
            time.sleep(1)
    for p in range(port + 1, port + 20):  # then pick the next free port
        try:
            return ThreadingHTTPServer((host, p), Handler)
        except OSError as exc:
            last_error = exc
    raise last_error  # type: ignore[misc]
