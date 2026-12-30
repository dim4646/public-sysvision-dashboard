"""Keeps a rolling history of readings in a small local SQLite database.

The database lives in your user data folder:
  ~/.local/share/sysvision/history.db        (Linux)
  %LOCALAPPDATA%\\SysVision\\history.db         (Windows)
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from typing import Any

from .config import user_data_dir

COLUMNS = ["cpu", "memory", "disk", "temp", "gpu", "down", "up"]


def main_disk_percent(disks: list[dict]) -> float | None:
    if not disks:
        return None
    for d in disks:
        if d["mount"] == "/" or d["mount"].upper().rstrip("\\") == "C:":
            return d["percent"]
    return disks[0]["percent"]


def hottest(snapshot: dict) -> float | None:
    temps = [t["current"] for t in snapshot.get("temperatures", [])]
    temps += [g["temperature"] for g in snapshot.get("gpus", []) if g.get("temperature") is not None]
    return max(temps) if temps else None


class History:
    def __init__(self, days: int = 7, path: str | None = None) -> None:
        self.days = max(1, int(days))
        if path is None:
            folder = user_data_dir()
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "history.db")
        self.path = path
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS samples (ts REAL PRIMARY KEY, cpu REAL, memory REAL, "
            "disk REAL, temp REAL, gpu REAL, down REAL, up REAL)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS alerts (ts REAL, kind TEXT, level TEXT, message TEXT, sent INTEGER)"
        )
        self._db.commit()
        # Sums for averaging the readings between two saves.
        self._acc: dict[str, list[float]] = {c: [] for c in COLUMNS}
        self._last_save = 0.0

    def add(self, snap: dict, interval: float) -> None:
        """Collect a reading; save the average every `interval` seconds."""
        values = {
            "cpu": snap["cpu"]["total"],
            "memory": snap["memory"]["percent"],
            "disk": main_disk_percent(snap["disks"]),
            "temp": hottest(snap),
            "gpu": next((g["load"] for g in snap.get("gpus", []) if g.get("load") is not None), None),
            "down": snap["network"]["down_bps"],
            "up": snap["network"]["up_bps"],
        }
        for k, v in values.items():
            if v is not None:
                self._acc[k].append(float(v))
        now = time.time()
        if now - self._last_save < interval:
            return
        row = [now] + [
            (sum(self._acc[c]) / len(self._acc[c])) if self._acc[c] else None for c in COLUMNS
        ]
        self._acc = {c: [] for c in COLUMNS}
        self._last_save = now
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO samples VALUES (?,?,?,?,?,?,?,?)", row)
            cutoff = now - self.days * 86400
            self._db.execute("DELETE FROM samples WHERE ts < ?", (cutoff,))
            self._db.execute("DELETE FROM alerts WHERE ts < ?", (cutoff,))
            self._db.commit()

    def query(self, hours: float = 24, max_points: int = 720) -> dict[str, Any]:
        since = time.time() - hours * 3600
        with self._lock:
            rows = self._db.execute(
                "SELECT ts, cpu, memory, disk, temp, gpu, down, up FROM samples WHERE ts >= ? ORDER BY ts",
                (since,),
            ).fetchall()
        # Average neighbouring rows so long periods stay quick to draw.
        if len(rows) > max_points:
            size = len(rows) / max_points
            merged = []
            for i in range(max_points):
                chunk = rows[int(i * size): int((i + 1) * size)] or [rows[-1]]
                cols = list(zip(*chunk))
                merged.append(tuple(
                    (sum(x for x in col if x is not None) / max(1, sum(1 for x in col if x is not None)))
                    if any(x is not None for x in col) else None
                    for col in cols
                ))
            rows = merged
        return {"hours": hours, "columns": ["ts"] + COLUMNS, "rows": rows}

    def log_alert(self, kind: str, level: str, message: str, sent: bool) -> None:
        with self._lock:
            self._db.execute("INSERT INTO alerts VALUES (?,?,?,?,?)",
                             (time.time(), kind, level, message, int(sent)))
            self._db.commit()

    def recent_alerts(self, limit: int = 20) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT ts, kind, level, message, sent FROM alerts ORDER BY ts DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"ts": r[0], "kind": r[1], "level": r[2], "message": r[3], "sent": bool(r[4])} for r in rows]
