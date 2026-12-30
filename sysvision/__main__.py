"""Start the dashboard: python -m sysvision"""

from __future__ import annotations

import argparse
import os
import threading
import webbrowser

import socket

from . import __version__
from . import config as config_mod
from .alerts import send_telegram
from .server import make_server


def _already_running(port: int) -> bool:
    import json
    import urllib.request

    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/info", timeout=1.5) as resp:
            return "cpu_model" in json.loads(resp.read().decode())
    except Exception:  # noqa: BLE001
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Live dashboard of your computer.")
    parser.add_argument("--port", type=int, default=8765, help="port to use (default 8765)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.add_argument("--no-history", action="store_true", help="do not save history")
    parser.add_argument("--test-telegram", action="store_true",
                        help="send one test message to Telegram and exit")
    args = parser.parse_args()

    if args.test_telegram:
        cfg = config_mod.load()
        if cfg.get("_error"):
            print(cfg["_error"])
        print(f"Settings file: {cfg.get('_path') or 'not found (see config.example.json)'}")
        ok, err = send_telegram(cfg["telegram"]["bot_token"].strip(), str(cfg["telegram"]["chat_id"]).strip(),
                                f"✅ SysVision on {socket.gethostname()} can send you alerts.")
        print("Test message sent. Check Telegram." if ok else f"Not sent: {err}")
        raise SystemExit(0 if ok else 1)

    url = f"http://127.0.0.1:{args.port}/"
    if not os.environ.pop("SYSVISION_RESTARTING", None) and _already_running(args.port):
        # SysVision is already running (for example started at sign-in): just show it.
        if not args.no_browser:
            webbrowser.open(url)
        return

    server = make_server(port=args.port, history=not args.no_history)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"SysVision {__version__}")
    print(f"Open this address in your browser: {url}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
