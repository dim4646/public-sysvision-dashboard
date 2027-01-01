"""Disk health in plain words, from the disk's own self-checks (SMART).

- Linux: asked from UDisks2, the system service that already reads SMART. No admin rights.
- Windows: the health that Windows reports for each disk (Get-PhysicalDisk).
When health cannot be read, SysVision says so instead of guessing.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time

from .collector import _powershell, _read, _run

_U = "org.freedesktop.UDisks2"
NEEDS_ADMIN = "SysVision cannot read this disk's health without administrator rights."


def _verdict(problems: list, warnings: list) -> dict:
    if problems:
        return {"level": "bad", "title": "This disk is failing",
                "text": "Copy your important files to another disk today, then replace this one. " + " ".join(problems)}
    if warnings:
        return {"level": "warn", "title": "This disk is starting to fail",
                "text": "Back up your important files soon and plan to replace it. " + " ".join(warnings)}
    return {"level": "ok", "title": "Healthy", "text": "The disk's own checks found no problems."}


def _unknown(text: str) -> dict:
    return {"level": "unknown", "title": "Health not available", "text": text}


def judge_ata(p: dict) -> dict:
    if not p.get("SmartSupported"):
        return _unknown("This disk does not report its health.")
    if not p.get("SmartEnabled"):
        return _unknown("Health reporting is turned off on this disk. An administrator can turn it on.")
    if not p.get("SmartUpdated"):
        return _unknown("The system has not read this disk's health yet. Look again in a few minutes.")
    bad, warn = [], []
    if p.get("SmartFailing"):
        bad.append("The disk itself warns that it is about to fail.")
    if p.get("SmartNumAttributesFailing", 0) > 0:
        bad.append("One of its measurements is past the maker's safe limit.")
    sectors = p.get("SmartNumBadSectors", 0)
    if sectors > 0:
        warn.append(f"It has {sectors} damaged {'spot' if sectors == 1 else 'spots'}.")
    if p.get("SmartNumAttributesFailedInThePast", 0) > 0:
        warn.append("One of its measurements was past the safe limit earlier.")
    test = str(p.get("SmartSelftestStatus", ""))
    if test == "fatal" or test.startswith("error"):
        warn.append("Its last self-test found a fault.")
    return _verdict(bad, warn)


def judge_nvme(p: dict, attrs: dict) -> dict:
    if not p.get("SmartUpdated"):
        return _unknown("The system has not read this disk's health yet. Look again in a few minutes.")
    flags = set(p.get("SmartCriticalWarning") or [])
    bad, warn = [], []
    if flags & {"degraded", "readonly"}:
        bad.append("The disk itself reports serious errors.")
    if "spare" in flags:
        warn.append("It is running out of spare space for worn parts.")
    used = attrs.get("percent_used")
    if isinstance(used, int) and used >= 90:
        warn.append(f"It has used {used}% of the writing life its maker expects.")
    result = _verdict(bad, warn)
    if result["level"] == "ok" and "temperature" in flags:
        return {"level": "warn", "title": "This disk is too hot",
                "text": "Heat shortens its life. Check the fans and that air can move around the computer."}
    return result


def _plain(value):
    """busctl writes {"type":..., "data":...} around every value."""
    return value.get("data") if isinstance(value, dict) else value


def parse_udisks(raw: str, nvme_attrs=lambda path: {}) -> list[dict]:
    objects = json.loads(raw)["data"][0]
    props = lambda ifaces, name: {k: _plain(v) for k, v in ifaces.get(name, {}).items()}  # noqa: E731
    devices = {}
    for path, ifaces in objects.items():
        if f"{_U}.Block" in ifaces and f"{_U}.Partition" not in ifaces:
            devices.setdefault(props(ifaces, f"{_U}.Block").get("Drive"), path.rsplit("/", 1)[-1])
    disks = []
    for path, ifaces in sorted(objects.items()):
        drive = props(ifaces, f"{_U}.Drive")
        if not drive or drive.get("Optical") or not drive.get("Size"):
            continue
        usb = drive.get("ConnectionBus") == "usb"
        ata, nvme = props(ifaces, f"{_U}.Drive.Ata"), props(ifaces, f"{_U}.NVMe.Controller")
        temp = hours = None
        if ata:
            health = judge_ata(ata)
            temp, hours = ata.get("SmartTemperature"), ata.get("SmartPowerOnSeconds", 0) / 3600
        elif nvme:
            health = judge_nvme(nvme, nvme_attrs(path))
            temp, hours = nvme.get("SmartTemperature"), nvme.get("SmartPowerOnHours")
        elif usb:
            health = _unknown("USB sticks and many USB disks do not report their health. Keep a copy of what is on it.")
        else:
            health = _unknown(NEEDS_ADMIN)
        known = health["level"] != "unknown"
        disks.append({
            "name": " ".join(x for x in (drive.get("Vendor"), drive.get("Model")) if x) or "Disk",
            "device": devices.get(path, ""), "size": drive["Size"],
            "temp_c": round(temp - 273.15) if known and temp and temp > 200 else None,
            "hours": int(hours) if known and hours and hours > 0 else None, **health})
    return disks


def _nvme_attrs(path: str) -> dict:
    raw = _run(["busctl", "--system", "--json=short", "call", _U, path, f"{_U}.NVMe.Controller",
                "SmartGetAttributes", "a{sv}", "0"])
    try:
        return {k: _plain(v) for k, v in json.loads(raw)["data"][0].items()}
    except (ValueError, KeyError, IndexError, AttributeError):
        return {}


def _linux() -> list[dict]:
    raw = _run(["busctl", "--system", "--json=short", "call", _U, "/org/freedesktop/UDisks2",
                "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"], timeout=10)
    if raw:
        return parse_udisks(raw, _nvme_attrs)
    disks = []  # no UDisks2 service: SMART needs root
    for dev in sorted(os.listdir("/sys/block")):
        if dev.startswith(("loop", "ram", "zram", "dm-", "md", "sr", "fd", "nbd")):
            continue
        size = int(_read(f"/sys/block/{dev}/size") or 0) * 512
        if size:
            disks.append({"name": _read(f"/sys/block/{dev}/device/model") or "Disk", "device": dev,
                          "size": size, "temp_c": None, "hours": None, **_unknown(NEEDS_ADMIN)})
    return disks


def parse_windows(raw: str) -> list[dict]:
    rows = json.loads(raw) if raw.strip() else []
    disks = []
    for r in rows if isinstance(rows, list) else [rows]:
        status, usb = r.get("Health"), r.get("Bus") == 7
        if usb and status == 0:  # Windows says "healthy" for USB disks it knows nothing about
            health = _unknown("USB sticks and many USB disks do not report their health. Keep a copy of what is on it.")
        elif status == 0:
            health = {"level": "ok", "title": "Healthy",
                      "text": "Windows reports no problems. A more detailed check needs administrator rights."}
        elif status == 1:
            health = _verdict([], ["Windows reports a warning for it."])
        elif status == 2:
            health = _verdict(["Windows reports it as unhealthy."], [])
        else:
            health = _unknown(NEEDS_ADMIN)
        disks.append({"name": (r.get("Name") or "Disk").strip(), "device": "", "size": r.get("Size") or 0,
                      "temp_c": None, "hours": None, **health})
    return disks


def _windows() -> list[dict]:
    return parse_windows(_powershell(
        "ConvertTo-Json -Compress @(Get-PhysicalDisk | ForEach-Object { [pscustomobject]@{"
        "Name=$_.FriendlyName; Size=[int64]$_.Size; "
        "Health=[int]$_.CimInstanceProperties['HealthStatus'].Value; "
        "Bus=[int]$_.CimInstanceProperties['BusType'].Value } })", timeout=20))


class DiskHealth:
    """Reads at most every five minutes; the values change slowly."""

    def __init__(self, max_age: float = 300) -> None:
        self.max_age = max_age
        self._last: dict | None = None
        self._time = 0.0
        self._lock = threading.Lock()

    def get(self) -> dict:
        with self._lock:
            if self._last is None or time.time() - self._time > self.max_age:
                try:
                    disks = _windows() if sys.platform.startswith("win") else \
                        _linux() if sys.platform.startswith("linux") else []
                    self._last = {"disks": disks}
                except Exception as exc:  # noqa: BLE001 - never break the dashboard
                    print(f"Disk health: {exc}")
                    self._last = {"disks": []}
                self._time = time.time()
            return self._last
