"""This computer's address on the local network and on the internet.

The internet (public) address is only known outside this computer, so SysVision asks a
small public service for it while the dashboard is open. The service sees the address
itself and nothing else about the computer. Turn it off in config.json:
"network": {"public_ip": false}
"""

from __future__ import annotations

import ipaddress
import socket
import threading
import time
import urllib.request

SERVICES = ("https://api.ipify.org", "https://ipv4.icanhazip.com", "https://checkip.amazonaws.com")


def local_ip() -> str | None:
    """The address used to reach the internet. Nothing is sent: UDP connect only picks a route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("1.1.1.1", 53))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return ip if ip != "0.0.0.0" else None


def _ask(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "SysVision"})
    with urllib.request.urlopen(req, timeout=4) as resp:
        ip = ipaddress.ip_address(resp.read(64).decode("ascii").strip())
    if not ip.is_global:
        raise ValueError("not an internet address")
    return str(ip)


class NetInfo:
    def __init__(self, public: bool = True, max_age: float = 1800) -> None:
        self.enabled = public
        self.max_age = max_age
        self._public: str | None = None
        self._for: str | None = None
        self._next = 0.0
        self._lock = threading.Lock()

    def get(self) -> dict:
        local = local_ip()
        with self._lock:
            if self.enabled and local and (time.time() >= self._next or local != self._for):
                self._public = None
                for url in SERVICES:
                    try:
                        self._public = _ask(url)
                        break
                    except (OSError, ValueError):
                        continue
                self._for = local
                self._next = time.time() + (self.max_age if self._public else 60)
            return {"local": local, "public": self._public if local else None, "public_enabled": self.enabled}
