"""Which programs are using the internet right now.

Linux: the system counts the bytes of every TCP connection and lets everyone read them
(`ss`). UDP connections (many videos and calls) have no such counter, so their programs
are listed as connected and their bytes show up under "everything else".
Windows: amounts per program need administrator rights, so only the programs that are
connected are listed.
"""

from __future__ import annotations

import ipaddress
import re
import shutil
import socket
import sys
import threading
import time

import psutil

from .collector import _run
from .netinfo import local_ip

_ADDR = re.compile(r"^(.*):(\d+)$")
_PROC = re.compile(r'\("((?:[^"\\]|\\.)*)",pid=(\d+)')


def is_internet(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip.strip("[]").split("%", 1)[0])
    except ValueError:
        return False
    return (getattr(addr, "ipv4_mapped", None) or addr).is_global and not addr.is_multicast


def _service_name(line: str) -> str:
    """Name of a system program from its service, when its process is hidden from us."""
    m = re.search(r" cgroup:(\S+)", line)
    unit = m[1].rsplit("/", 1)[-1] if m else ""
    if unit.startswith("docker-"):
        return "Docker container"
    return unit[:-8] if unit.endswith(".service") else "System programs"


def parse_ss(text: str) -> list[dict]:
    """One entry per internet connection."""
    out = []
    for line in text.splitlines():
        words = line.split()
        if len(words) < 4 or words[0] not in ("tcp", "udp"):
            continue
        ends = [m for m in (_ADDR.match(w) for w in words[1:8]) if m][:2]
        if len(ends) < 2 or not is_internet(ends[1][1]):
            continue
        proc = _PROC.search(line)
        num = lambda key: int(m[1]) if (m := re.search(rf"\b{key}:(\d+)", line)) else 0  # noqa: E731,B023
        sock = re.search(r" sk:(\S+)", line)
        out.append({
            "id": (words[0], sock[1] if sock else (ends[0][0], ends[1][0])),
            "udp": words[0] == "udp",
            "program": proc[1] if proc else _service_name(line),
            "pid": int(proc[2]) if proc else None,
            "down": num("bytes_received"),
            "up": num("bytes_acked") or num("bytes_sent"),
        })
    return out


def _full_name(conn: dict) -> str:
    try:
        return psutil.Process(conn["pid"]).name() if conn["pid"] else conn["program"]
    except (psutil.Error, OSError):
        return conn["program"]


def compare(old: dict, new: list[dict], seconds: float) -> dict:
    """Speeds per program between two readings. A connection that is new starts from zero."""
    programs: dict[str, dict] = {}
    for c in new:
        row = programs.setdefault(c["program"], {"program": c["program"], "down_bps": 0.0, "up_bps": 0.0,
                                                 "connections": 0, "udp": False})
        row["connections"] += 1
        if c["udp"]:
            row["udp"] = True
            continue
        was = old.get(c["id"], (0, 0))
        row["down_bps"] += max(0, c["down"] - was[0]) / seconds
        row["up_bps"] += max(0, c["up"] - was[1]) / seconds
    return programs


def _interface_bytes() -> tuple[int, int] | None:
    """Bytes through the connection that reaches the internet."""
    ip = local_ip()
    for name, addrs in psutil.net_if_addrs().items():
        if ip and any(a.family == socket.AF_INET and a.address == ip for a in addrs):
            c = psutil.net_io_counters(pernic=True).get(name)
            return (c.bytes_recv, c.bytes_sent) if c else None
    return None


class Traffic:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sample: tuple | None = None
        self._last: dict | None = None

    def _read(self) -> tuple:
        conns = parse_ss(_run(["ss", "-tuinpHOe", "state", "established"]))
        for c in conns:
            c["program"] = _full_name(c)
        return time.monotonic(), conns, _interface_bytes()

    def _measure(self) -> dict:
        if not (sys.platform.startswith("linux") and shutil.which("ss")):
            return self._connected_only()
        if self._sample is None or time.monotonic() - self._sample[0] > 15:
            self._sample = self._read()
            time.sleep(1)
        t0, old, total0 = self._sample
        self._sample = t1, new, total1 = self._read()
        seconds = max(0.1, t1 - t0)
        programs = compare({c["id"]: (c["down"], c["up"]) for c in old}, new, seconds)
        rest = None
        if total0 and total1:
            rest = {"down_bps": max(0.0, (total1[0] - total0[0]) / seconds - sum(p["down_bps"] for p in programs.values())),
                    "up_bps": max(0.0, (total1[1] - total0[1]) / seconds - sum(p["up_bps"] for p in programs.values()))}
        return {"amounts": True, "programs": list(programs.values()), "rest": rest}

    def _connected_only(self) -> dict:
        programs: dict[str, dict] = {}
        for c in psutil.net_connections(kind="inet"):
            if not c.raddr or not is_internet(c.raddr.ip) or \
                    (c.type == socket.SOCK_STREAM and c.status != psutil.CONN_ESTABLISHED):
                continue
            name = _full_name({"pid": c.pid, "program": "System programs"})
            row = programs.setdefault(name, {"program": name, "down_bps": None, "up_bps": None,
                                             "connections": 0, "udp": False})
            row["connections"] += 1
        return {"amounts": False, "programs": list(programs.values()), "rest": None}

    def get(self) -> dict:
        with self._lock:  # several tabs share one reading
            if self._last is None or time.monotonic() - self._last["_at"] > 1.5:
                try:
                    data = self._measure()
                    data["programs"].sort(key=lambda p: (-((p["down_bps"] or 0) + (p["up_bps"] or 0)),
                                                         -p["connections"], p["program"].lower()))
                except Exception as exc:  # noqa: BLE001 - never break the dashboard
                    print(f"Program traffic: {exc}")
                    data = {"amounts": False, "programs": [], "rest": None, "error": "Could not read the connections."}
                self._last = {**data, "_at": time.monotonic()}
            return {k: v for k, v in self._last.items() if k != "_at"}
