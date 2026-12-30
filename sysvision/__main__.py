"""Start the dashboard: python -m sysvision"""

from __future__ import annotations

import argparse
import threading
import webbrowser

from . import __version__
from .server import make_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Live dashboard of your computer.")
    parser.add_argument("--port", type=int, default=8765, help="port to use (default 8765)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args()

    server = make_server(port=args.port)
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
