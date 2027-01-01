"""Collects information about the computer this program runs on.

Everything here works on Linux and Windows. When a piece of hardware or a
sensor is not available (for example temperatures on many Windows PCs, or a
computer without a dedicated graphics card), the value is simply reported as
"not available" instead of crashing.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from typing import Any

import psutil

IS_WINDOWS = sys.platform.startswith("win")
IS_LINUX = sys.platform.startswith("linux")

# Hide console windows when calling helper tools on Windows.
_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0


def _run(cmd: list[str], timeout: float = 4.0) -> str:
    """Run a helper command and return its output, or "" if it fails."""
    try:
        out = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _powershell(script: str, timeout: float = 6.0) -> str:
    if not IS_WINDOWS:
        return ""
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        return ""
    return _run([exe, "-NoProfile", "-NonInteractive", "-Command", script], timeout)


def _read(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _safe(fn, default=None):
    try:
        return fn()
    except Exception:  # noqa: BLE001 - sensors fail in many odd ways
        return default


# --------------------------------------------------------------------------
# Static information (read once at start)
# --------------------------------------------------------------------------

def _cpu_model() -> str:
    if IS_LINUX:
        for line in _read("/proc/cpuinfo").splitlines():
            if line.lower().startswith(("model name", "hardware", "processor\t: arm")):
                return line.split(":", 1)[1].strip()
        model = _read("/sys/firmware/devicetree/base/model").strip("\x00")
        if model:
            return model
    if IS_WINDOWS:
        name = _powershell("(Get-CimInstance Win32_Processor | Select-Object -First 1).Name")
        if name:
            return name
    return platform.processor() or platform.machine() or "Unknown processor"


def _os_name() -> str:
    if IS_LINUX:
        for line in _read("/etc/os-release").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip('"')
        return f"Linux {platform.release()}"
    if IS_WINDOWS:
        caption = _powershell("(Get-CimInstance Win32_OperatingSystem).Caption")
        if caption:
            return caption
        return f"Windows {platform.release()} ({platform.version()})"
    return f"{platform.system()} {platform.release()}"


def _computer_model() -> str:
    if IS_LINUX:
        vendor = _read("/sys/class/dmi/id/sys_vendor")
        product = _read("/sys/class/dmi/id/product_name")
        text = " ".join(p for p in (vendor, product) if p and "to be filled" not in p.lower())
        if text:
            return text
        model = _read("/sys/firmware/devicetree/base/model").strip("\x00")
        if model:
            return model
    if IS_WINDOWS:
        text = _powershell(
            "$c = Get-CimInstance Win32_ComputerSystem; \"$($c.Manufacturer) $($c.Model)\""
        )
        if text:
            return text
    return "Unknown"


def _gpu_names_static() -> list[str]:
    names: list[str] = []
    if IS_WINDOWS:
        out = _powershell("Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }")
        names = [n.strip() for n in out.splitlines() if n.strip()]
    elif IS_LINUX and shutil.which("lspci"):
        for line in _run(["lspci"]).splitlines():
            low = line.lower()
            if "vga compatible" in low or "3d controller" in low or "display controller" in low:
                names.append(line.split(":", 2)[-1].strip())
    return names


def static_info() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    boot = psutil.boot_time()
    freq = _safe(psutil.cpu_freq)
    return {
        "hostname": socket.gethostname(),
        "os": _os_name(),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "computer_model": _computer_model(),
        "cpu_model": _cpu_model(),
        "cpu_physical_cores": psutil.cpu_count(logical=False) or psutil.cpu_count() or 1,
        "cpu_logical_cores": psutil.cpu_count() or 1,
        "cpu_max_mhz": round(freq.max) if freq and freq.max else None,
        "memory_total": vm.total,
        "swap_total": psutil.swap_memory().total,
        "boot_time": _dt.datetime.fromtimestamp(boot).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "gpu_names": _gpu_names_static(),
        "platform": "windows" if IS_WINDOWS else ("linux" if IS_LINUX else sys.platform),
    }


# --------------------------------------------------------------------------
# Live readings
# --------------------------------------------------------------------------

def _gpus_live() -> list[dict[str, Any]]:
    """Live GPU readings. NVIDIA via nvidia-smi, AMD/Intel via Linux sysfs."""
    gpus: list[dict[str, Any]] = []
    if shutil.which("nvidia-smi"):
        out = _run([
            "nvidia-smi",
            "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,fan.speed",
            "--format=csv,noheader,nounits",
        ])
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 7:
                continue

            def num(v):
                try:
                    return float(v)
                except ValueError:
                    return None

            gpus.append({
                "name": parts[0],
                "load": num(parts[1]),
                "memory_used": (num(parts[2]) or 0) * 1024 * 1024 if num(parts[2]) is not None else None,
                "memory_total": (num(parts[3]) or 0) * 1024 * 1024 if num(parts[3]) is not None else None,
                "temperature": num(parts[4]),
                "power_w": num(parts[5]),
                "fan": num(parts[6]),
            })
    if IS_LINUX and not gpus:
        base = "/sys/class/drm"
        try:
            cards = sorted(c for c in os.listdir(base) if c.startswith("card") and "-" not in c)
        except OSError:
            cards = []
        for card in cards:
            dev = os.path.join(base, card, "device")
            busy = _read(os.path.join(dev, "gpu_busy_percent"))
            used = _read(os.path.join(dev, "mem_info_vram_used"))
            total = _read(os.path.join(dev, "mem_info_vram_total"))
            if not (busy or total):
                continue
            temp = None
            hw = os.path.join(dev, "hwmon")
            try:
                for h in os.listdir(hw):
                    t = _read(os.path.join(hw, h, "temp1_input"))
                    if t:
                        temp = int(t) / 1000
                        break
            except OSError:
                pass
            gpus.append({
                "name": f"Graphics card ({card})",
                "load": float(busy) if busy else None,
                "memory_used": int(used) if used else None,
                "memory_total": int(total) if total else None,
                "temperature": temp,
                "power_w": None,
                "fan": None,
            })
    return gpus


def _temperatures() -> list[dict[str, Any]]:
    readings: list[dict[str, Any]] = []
    fn = getattr(psutil, "sensors_temperatures", None)
    if fn:
        data = _safe(fn, {}) or {}
        for chip, entries in data.items():
            for i, e in enumerate(entries):
                if e.current is None or e.current <= 0 or e.current > 150:
                    continue
                label = e.label or (chip if len(entries) == 1 else f"{chip} #{i + 1}")
                readings.append({
                    "chip": chip,
                    "label": label,
                    "current": round(e.current, 1),
                    "high": e.high if e.high and e.high < 150 else None,
                    "critical": e.critical if e.critical and e.critical < 150 else None,
                })
    if IS_WINDOWS and not readings:
        # Works on some PCs only (often needs administrator rights).
        out = _powershell(
            "Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature "
            "-ErrorAction SilentlyContinue | ForEach-Object { $_.CurrentTemperature }",
            timeout=4,
        )
        for i, line in enumerate(out.splitlines()):
            try:
                celsius = int(line.strip()) / 10 - 273.15
            except ValueError:
                continue
            if 0 < celsius < 150:
                readings.append({"chip": "acpi", "label": f"System zone {i + 1}",
                                 "current": round(celsius, 1), "high": None, "critical": None})
    return readings


def _fans() -> list[dict[str, Any]]:
    fn = getattr(psutil, "sensors_fans", None)
    if not fn:
        return []
    out = []
    for chip, entries in (_safe(fn, {}) or {}).items():
        for e in entries:
            out.append({"label": e.label or chip, "rpm": e.current})
    return out


def _battery() -> dict[str, Any] | None:
    b = _safe(psutil.sensors_battery)
    if b is None:
        return None
    secs = b.secsleft
    if secs in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) or secs is None or secs < 0:
        secs = None
    return {"percent": round(b.percent, 1), "plugged": b.power_plugged, "seconds_left": secs}


_SKIP_FS = {"squashfs", "tmpfs", "devtmpfs", "overlay", "proc", "sysfs", "cgroup", "cgroup2",
            "autofs", "debugfs", "tracefs", "securityfs", "pstore", "efivarfs", "fuse.snapfuse",
            "ramfs", "nsfs", "fusectl", "configfs", "binfmt_misc", "mqueue", "hugetlbfs"}


def _disks() -> list[dict[str, Any]]:
    disks = []
    seen = set()
    for p in _safe(lambda: psutil.disk_partitions(all=False), []) or []:
        if p.fstype.lower() in _SKIP_FS or not p.fstype:
            continue
        if IS_WINDOWS and "cdrom" in p.opts:
            continue
        if p.mountpoint.startswith(("/snap", "/boot/efi", "/var/lib/docker")):
            continue
        u = _safe(lambda: psutil.disk_usage(p.mountpoint))
        if not u or u.total == 0:
            continue
        key = (p.device, u.total)
        if key in seen:
            continue
        seen.add(key)
        disks.append({
            "device": p.device,
            "mount": p.mountpoint,
            "fstype": p.fstype,
            "total": u.total,
            "used": u.used,
            "free": u.free,
            "percent": u.percent,
        })
    if not disks:  # Containers and unusual setups: at least show the main drive.
        root = "C:\\" if IS_WINDOWS else "/"
        u = _safe(lambda: psutil.disk_usage(root))
        if u:
            disks.append({"device": root, "mount": root, "fstype": "", "total": u.total,
                          "used": u.used, "free": u.free, "percent": u.percent})
    return disks


def _network_interfaces() -> list[dict[str, Any]]:
    addrs = _safe(psutil.net_if_addrs, {}) or {}
    stats = _safe(psutil.net_if_stats, {}) or {}
    out = []
    for name, entries in addrs.items():
        st = stats.get(name)
        ipv4 = [a.address for a in entries if a.family == socket.AF_INET]
        ipv6 = [a.address.split("%")[0] for a in entries if a.family == socket.AF_INET6]
        mac = next((a.address for a in entries if a.family == getattr(psutil, "AF_LINK", -1)), "")
        if name.lower().startswith(("lo", "loopback")):
            continue
        out.append({
            "name": name,
            "up": bool(st.isup) if st else False,
            "speed_mbps": st.speed if st and st.speed else None,
            "ipv4": ipv4,
            "ipv6": ipv6[:2],
            "mac": mac,
        })
    out.sort(key=lambda i: (not i["up"], not i["ipv4"], i["name"]))
    return out


def _top_processes(limit: int = 8) -> dict[str, Any]:
    procs = []
    count = psutil.cpu_count() or 1
    for p in psutil.process_iter(["pid", "name", "memory_info", "username"]):
        try:
            cpu = p.cpu_percent(None) / count
            mem = p.info["memory_info"].rss if p.info.get("memory_info") else 0
            name = p.info.get("name") or "?"
            if name in ("System Idle Process", "Idle"):
                continue
            procs.append({"pid": p.info["pid"], "name": name, "cpu": round(cpu, 1), "memory": mem})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    by_cpu = sorted(procs, key=lambda x: x["cpu"], reverse=True)[:limit]
    by_mem = sorted(procs, key=lambda x: x["memory"], reverse=True)[:limit]
    return {"by_cpu": by_cpu, "by_memory": by_mem, "total": len(procs)}


def _busy_percent(before: list, after: list) -> list[float]:
    """How busy each core was between two psutil.cpu_times(percpu=True) readings.

    psutil.cpu_percent() remembers its last reading per thread. Every web request runs in
    a new thread, so on Windows it kept starting over and always said 0%.
    """
    result = []
    for old, new in zip(before, after):
        # Each counter may only grow; small steps back (seen on some systems) count as 0.
        spent = {f: max(0.0, getattr(new, f) - getattr(old, f)) for f in new._fields}
        # Linux already counts guest time inside user and nice.
        total = sum(v for f, v in spent.items() if f not in ("guest", "guest_nice"))
        idle = spent["idle"] + spent.get("iowait", 0.0)
        result.append(round(100 * (total - idle) / total, 1) if total > 0 else 0.0)
    return result


class Collector:
    """Keeps the previous counters so it can report speeds (per second)."""

    def __init__(self) -> None:
        self.static = static_info()
        self._last_net = psutil.net_io_counters()
        self._last_disk = _safe(psutil.disk_io_counters)
        self._last_time = time.time()
        self._last_cpu = psutil.cpu_times(percpu=True)
        for p in psutil.process_iter():
            _safe(lambda: p.cpu_percent(None))
        self._slow_cache: dict[str, Any] = {}
        self._slow_time = 0.0

    def _slow(self) -> dict[str, Any]:
        """Readings that are expensive: refreshed every 5 seconds."""
        now = time.time()
        if now - self._slow_time > 5 or not self._slow_cache:
            self._slow_cache = {
                "disks": _disks(),
                "gpus": _gpus_live(),
                "temperatures": _temperatures(),
                "fans": _fans(),
                "interfaces": _network_interfaces(),
                "connections": _safe(lambda: len(psutil.net_connections(kind="inet")), None),
            }
            self._slow_time = now
        return self._slow_cache

    def snapshot(self) -> dict[str, Any]:
        now = time.time()
        dt = max(now - self._last_time, 0.001)

        cpu_times = psutil.cpu_times(percpu=True)
        per_core = _busy_percent(self._last_cpu, cpu_times)
        self._last_cpu = cpu_times
        cpu_total = round(sum(per_core) / len(per_core), 1) if per_core else 0.0
        freq = _safe(psutil.cpu_freq)
        load = _safe(psutil.getloadavg) if hasattr(psutil, "getloadavg") else None

        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()

        net = psutil.net_io_counters()
        down = (net.bytes_recv - self._last_net.bytes_recv) / dt
        up = (net.bytes_sent - self._last_net.bytes_sent) / dt
        self._last_net = net

        disk_io = _safe(psutil.disk_io_counters)
        read_s = write_s = None
        if disk_io and self._last_disk:
            read_s = max((disk_io.read_bytes - self._last_disk.read_bytes) / dt, 0)
            write_s = max((disk_io.write_bytes - self._last_disk.write_bytes) / dt, 0)
        self._last_disk = disk_io
        self._last_time = now

        slow = self._slow()
        return {
            "time": now,
            "uptime_seconds": int(now - psutil.boot_time()),
            "cpu": {
                "total": cpu_total,
                "per_core": per_core,
                "mhz": round(freq.current) if freq and freq.current else None,
                "load_avg": [round(x, 2) for x in load] if load else None,
            },
            "memory": {
                "total": vm.total,
                "used": vm.total - vm.available,
                "available": vm.available,
                "percent": vm.percent,
                "swap_total": sw.total,
                "swap_used": sw.used,
                "swap_percent": sw.percent,
            },
            "network": {
                "down_bps": max(down, 0),
                "up_bps": max(up, 0),
                "total_recv": net.bytes_recv,
                "total_sent": net.bytes_sent,
                "interfaces": slow["interfaces"],
                "connections": slow["connections"],
            },
            "disk_io": {"read_bps": read_s, "write_bps": write_s},
            "disks": slow["disks"],
            "gpus": slow["gpus"],
            "temperatures": slow["temperatures"],
            "fans": slow["fans"],
            "battery": _battery(),
            "processes": _top_processes(),
        }


if __name__ == "__main__":
    c = Collector()
    time.sleep(1)
    print(json.dumps({"static": c.static, "live": c.snapshot()}, indent=2, default=str))
