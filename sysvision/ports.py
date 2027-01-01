"""Open ports: which programs on this computer are waiting for connections.

Read-only: SysVision only looks, it never opens or closes anything.
Each port is put in one of two groups:
  - "local": it only listens inside this computer (127.0.0.1 / ::1), nobody else can reach it;
  - "network": it listens on the network too (0.0.0.0, :: or a network address), so other
    devices on your network can try to connect. These are the ones worth checking.
"""

from __future__ import annotations

import ipaddress
import socket
import sys
import threading
import time
from collections import namedtuple

import psutil

_Conn = namedtuple("_Conn", "fd family type laddr raddr status pid")

# Plain-language names for common ports. Used when the program name alone says little.
KNOWN_PORTS = {
    20: "File transfer (FTP data)",
    21: "File transfer (FTP)",
    22: "Remote login (SSH)",
    23: "Old remote login (Telnet, not secure)",
    25: "Sending email (SMTP)",
    53: "Name lookup for websites (DNS)",
    67: "Hands out network addresses (DHCP)",
    68: "Gets a network address (DHCP)",
    80: "Web server (HTTP)",
    110: "Reading email (POP3)",
    111: "Network file services helper (rpcbind)",
    123: "Clock synchronisation (NTP)",
    135: "Windows remote services (RPC)",
    137: "Windows network names (NetBIOS)",
    138: "Windows network names (NetBIOS)",
    139: "Windows file sharing (NetBIOS)",
    143: "Reading email (IMAP)",
    161: "Network device monitoring (SNMP)",
    443: "Secure web server (HTTPS)",
    445: "File and printer sharing (SMB)",
    465: "Sending email (SMTP, secure)",
    548: "Apple file sharing (AFP)",
    554: "Camera video stream (RTSP)",
    587: "Sending email (SMTP)",
    631: "Printing (CUPS / IPP)",
    993: "Reading email (IMAP, secure)",
    995: "Reading email (POP3, secure)",
    1433: "Database (Microsoft SQL Server)",
    1883: "Smart-device messages (MQTT)",
    1900: "Device discovery (UPnP / SSDP)",
    2049: "Network file sharing (NFS)",
    3000: "Web app (often a development server or Grafana)",
    3306: "Database (MySQL / MariaDB)",
    3389: "Remote Desktop",
    5000: "Web app or local service",
    5353: "Device discovery on the local network (mDNS / Bonjour)",
    5355: "Windows name discovery (LLMNR)",
    5432: "Database (PostgreSQL)",
    5678: "Automation (n8n)",
    5900: "Screen sharing (VNC)",
    6379: "Database cache (Redis)",
    8000: "Web app",
    8080: "Web app or web admin page",
    8443: "Secure web app or admin page",
    8765: "SysVision (this dashboard)",
    8883: "Smart-device messages (MQTT, secure)",
    9000: "Web admin page (often Portainer)",
    9090: "Web admin page (often Prometheus or Cockpit)",
    9100: "Computer statistics for monitoring (Prometheus node exporter) or a network printer",
    9443: "Secure web admin page (often Portainer)",
    11434: "Local AI models (Ollama)",
    27017: "Database (MongoDB)",
    51820: "VPN (WireGuard)",
}

# Plain-language names for common programs.
KNOWN_PROGRAMS = {
    "sshd": "Remote login (SSH)",
    "cupsd": "Printing service",
    "cups-browsed": "Printer discovery",
    "avahi-daemon": "Device discovery on the local network",
    "systemd-resolved": "Website name lookup helper",
    "systemd-resolve": "Website name lookup helper",
    "dnsmasq": "Name lookup and network addresses",
    "docker-proxy": "Docker container",
    "dockerd": "Docker",
    "containerd": "Docker",
    "rpcbind": "Network file services helper",
    "smbd": "File sharing (Samba)",
    "nmbd": "Windows network names (Samba)",
    "postgres": "Database (PostgreSQL)",
    "mysqld": "Database (MySQL)",
    "mariadbd": "Database (MariaDB)",
    "redis-server": "Database cache (Redis)",
    "nginx": "Web server (nginx)",
    "apache2": "Web server (Apache)",
    "httpd": "Web server (Apache)",
    "ollama": "Local AI models (Ollama)",
    "svchost.exe": "Windows system service",
    "lsass.exe": "Windows security service",
    "wininit.exe": "Windows system",
    "services.exe": "Windows services",
    "spoolsv.exe": "Windows printing",
    "system": "Windows system",
    "chrome": "Google Chrome",
    "chrome.exe": "Google Chrome",
    "firefox": "Firefox",
    "firefox.exe": "Firefox",
    "spotify": "Spotify",
    "spotify.exe": "Spotify",
    "steam": "Steam",
    "steam.exe": "Steam",
    "code": "Visual Studio Code",
    "code.exe": "Visual Studio Code",
}


def _scope(ip: str) -> str:
    """'local' if only this computer can reach the address, otherwise 'network'."""
    ip = (ip or "").split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return "network"
    if addr.is_loopback:
        return "local"
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped and addr.ipv4_mapped.is_loopback:
        return "local"
    return "network"


def _address_words(ip: str) -> str:
    ip = (ip or "").split("%", 1)[0]
    if ip in ("0.0.0.0", "::", ""):
        return "all network connections"
    try:
        if ipaddress.ip_address(ip).is_loopback:
            return "this computer only"
    except ValueError:
        pass
    return ip


def _connections():
    """All sockets, even where the system hides some of them without admin rights."""
    try:
        return psutil.net_connections(kind="inet"), False
    except (psutil.AccessDenied, PermissionError):
        # Fallback: look at the programs we are allowed to see, one by one.
        conns, hidden = [], True
        for proc in psutil.process_iter(["pid"]):
            try:
                getter = getattr(proc, "net_connections", None) or proc.connections
                for c in getter(kind="inet"):
                    conns.append(_Conn(c.fd, c.family, c.type, c.laddr, c.raddr, c.status, proc.pid))
            except (psutil.Error, AttributeError):
                continue
        return conns, hidden


_name_cache: dict[int, tuple[str, str, str]] = {}


def _program(pid):
    """(program name, full path, user) for a process id, or unknown values."""
    if not pid:
        return "", "", ""
    if pid in _name_cache:
        return _name_cache[pid]
    name = exe = user = ""
    try:
        p = psutil.Process(pid)
        name = p.name()
        try:
            exe = p.exe()
        except (psutil.Error, OSError):
            pass
        try:
            user = p.username()
        except (psutil.Error, OSError, KeyError):
            pass
    except (psutil.Error, OSError):
        pass
    _name_cache[pid] = (name, exe, user)
    return _name_cache[pid]


def _describe(port: int, name: str) -> str:
    key = name.lower()
    if key in KNOWN_PROGRAMS and key not in ("docker-proxy",):
        return KNOWN_PROGRAMS[key]
    if key.startswith("python"):
        base = "Python program"
        if port in KNOWN_PORTS:
            return f"{base} · {KNOWN_PORTS[port]}"
        return base
    if key == "docker-proxy":
        return f"Docker container · {KNOWN_PORTS[port]}" if port in KNOWN_PORTS else "Docker container"
    return KNOWN_PORTS.get(port, "")


def scan() -> dict:
    conns, fallback = _connections()
    _name_cache.clear()
    rows: dict[tuple, dict] = {}
    for c in conns:
        if not c.laddr:
            continue
        is_tcp = c.type == socket.SOCK_STREAM
        if is_tcp and c.status != psutil.CONN_LISTEN:
            continue
        if not is_tcp and c.raddr:
            continue  # a UDP socket talking to one other computer is not "open"
        ip, port = c.laddr.ip, c.laddr.port
        proto = "TCP" if is_tcp else "UDP"
        scope = _scope(ip)
        name, exe, user = _program(c.pid)
        key = (proto, port, scope, c.pid or name)
        row = rows.get(key)
        if row is None:
            row = rows[key] = {
                "port": port,
                "protocol": proto,
                "scope": scope,
                "addresses": [],
                "program": name or "",
                "path": exe,
                "user": user,
                "pid": c.pid,
                "known": bool(name),
                "description": _describe(port, name),
            }
        words = _address_words(ip)
        if words not in row["addresses"]:
            row["addresses"].append(words)
    items = sorted(rows.values(), key=lambda r: (r["scope"] != "network", r["protocol"] != "TCP", r["port"]))
    # UDP client sockets on high random ports are just apps talking out; keep the list readable.
    items = [r for r in items if not (r["protocol"] == "UDP" and r["port"] >= 32768 and r["scope"] == "local")]
    hidden_names = sum(1 for r in items if not r["known"])
    return {
        "ports": items,
        "network": sum(1 for r in items if r["scope"] == "network"),
        "local": sum(1 for r in items if r["scope"] == "local"),
        "unknown_programs": hidden_names,
        "limited": fallback,
        "platform": "windows" if sys.platform.startswith("win") else "linux" if sys.platform.startswith("linux") else sys.platform,
        "time": time.time(),
    }


class PortWatcher:
    """Keeps the latest scan for a few seconds so several tabs do not scan at once."""

    def __init__(self, max_age: float = 5.0) -> None:
        self.max_age = max_age
        self._last: dict | None = None
        self._lock = threading.Lock()

    def get(self, fresh: bool = False) -> dict:
        with self._lock:
            if fresh or self._last is None or time.time() - self._last["time"] > self.max_age:
                try:
                    self._last = scan()
                except Exception as exc:  # noqa: BLE001 - never break the dashboard
                    self._last = {"ports": [], "network": 0, "local": 0, "unknown_programs": 0,
                                  "limited": True, "error": f"Could not read open ports: {exc}",
                                  "time": time.time()}
            return self._last
