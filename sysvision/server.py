"""A tiny local web server that shows the dashboard in your browser.

It only listens on this computer (127.0.0.1), so nobody else on the network
can see your information.
"""

from __future__ import annotations

import json
import mimetypes
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import config as config_mod
from .alerts import AlertWatcher
from .collector import Collector
from .history import History

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class _State:
    collector: Collector | None = None
    lock = threading.Lock()
    last: dict | None = None
    last_time = 0.0
    history: History | None = None
    watcher: AlertWatcher | None = None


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

    def do_GET(self):  # noqa: N802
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
        if path == "/api/info":
            body = json.dumps(_State.collector.static, default=str).encode()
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
    last_error = None
    for p in range(port, port + 20):  # pick the next free port if busy
        try:
            return ThreadingHTTPServer((host, p), Handler)
        except OSError as exc:
            last_error = exc
    raise last_error  # type: ignore[misc]
