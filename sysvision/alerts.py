"""Watches the readings and sends Telegram messages when something needs attention."""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request



def send_telegram(token: str, chat_id: str, text: str, timeout: float = 10) -> tuple[bool, str]:
    """Send one Telegram message. Returns (ok, error text)."""
    if not token or not chat_id:
        return False, "Telegram is not set up"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout) as resp:
            body = json.loads(resp.read().decode() or "{}")
            return bool(body.get("ok")), body.get("description", "")
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode()).get("description", "")
        except Exception:  # noqa: BLE001
            detail = ""
        return False, f"Telegram answered {exc.code} {detail}".strip()
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return False, f"Could not reach Telegram: {exc}"


class AlertWatcher:
    def __init__(self, cfg: dict, history=None) -> None:
        self.cfg = cfg
        self.rules = cfg["alerts"]
        self.token = cfg["telegram"]["bot_token"].strip()
        self.chat_id = str(cfg["telegram"]["chat_id"]).strip()
        self.history = history
        self.host = socket.gethostname()
        self.active: dict[str, float] = {}      # alert kind -> when it was last sent
        self.cpu_busy_since: float | None = None
        self.recent: list[dict] = []             # used when history is off

    @property
    def telegram_ready(self) -> bool:
        return bool(self.token and self.chat_id)

    def _checks(self, snap: dict) -> dict[str, tuple[bool, str]]:
        r = self.rules
        out: dict[str, tuple[bool, str]] = {}
        now = time.time()

        cpu_temps = [t["current"] for t in snap["temperatures"]]
        if cpu_temps:
            t = max(cpu_temps)
            out["cpu_temp"] = (t >= r["cpu_temp_c"], f"🌡 The computer is running hot: {t:.0f} °C (limit {r['cpu_temp_c']} °C).")
        gpu_temps = [g["temperature"] for g in snap["gpus"] if g.get("temperature") is not None]
        if gpu_temps:
            t = max(gpu_temps)
            out["gpu_temp"] = (t >= r["gpu_temp_c"], f"🌡 The graphics card is hot: {t:.0f} °C (limit {r['gpu_temp_c']} °C).")

        for d in snap["disks"]:
            free_gb = d["free"] / 1024 ** 3
            out[f"disk:{d['mount']}"] = (
                d["percent"] >= r["disk_percent"],
                f"💾 Drive {d['mount']} is {d['percent']:.0f}% full, only {free_gb:.1f} GB free.",
            )

        mem = snap["memory"]["percent"]
        out["memory"] = (mem >= r["memory_percent"], f"🧠 Memory is {mem:.0f}% full. Programs may slow down.")

        cpu = snap["cpu"]["total"]
        if cpu >= r["cpu_percent"]:
            self.cpu_busy_since = self.cpu_busy_since or now
        else:
            self.cpu_busy_since = None
        busy_min = (now - self.cpu_busy_since) / 60 if self.cpu_busy_since else 0
        out["cpu_busy"] = (
            busy_min >= r["cpu_minutes"],
            f"⚙️ The processor has been working at {cpu:.0f}% for {busy_min:.0f} minutes.",
        )

        b = snap.get("battery")
        if b:
            out["battery"] = (
                (not b["plugged"]) and b["percent"] <= r["battery_percent"],
                f"🔋 Battery is low: {b['percent']:.0f}%. Plug in the charger.",
            )
        return out

    def _record(self, kind: str, level: str, message: str, sent: bool) -> None:
        if self.history:
            self.history.log_alert(kind, level, message, sent)
        else:
            self.recent.insert(0, {"ts": time.time(), "kind": kind, "level": level, "message": message, "sent": sent})
            del self.recent[30:]

    def check(self, snap: dict) -> None:
        if not self.rules.get("enabled", True):
            return
        now = time.time()
        repeat = max(1, self.rules["repeat_minutes"]) * 60
        for kind, (bad, message) in self._checks(snap).items():
            if bad:
                last = self.active.get(kind)
                if last is None or now - last >= repeat:
                    text = f"⚠️ SysVision · {self.host}\n{message}"
                    ok, _ = send_telegram(self.token, self.chat_id, text) if self.telegram_ready else (False, "")
                    self.active[kind] = now
                    self._record(kind, "warning", message, ok)
            elif kind in self.active:
                del self.active[kind]
                label = kind.split(":", 1)[-1] if kind.startswith("disk:") else kind.replace("_", " ")
                message = f"✅ Back to normal: {label}."
                ok = False
                if self.telegram_ready and self.rules.get("notify_recovery", True):
                    ok, _ = send_telegram(self.token, self.chat_id, f"SysVision · {self.host}\n{message}")
                self._record(kind, "ok", message, ok)

    def recent_alerts(self) -> list[dict]:
        return self.history.recent_alerts() if self.history else self.recent

    def status(self) -> dict:
        return {
            "enabled": bool(self.rules.get("enabled", True)),
            "telegram_ready": self.telegram_ready,
            "rules": {k: v for k, v in self.rules.items()},
            "active": sorted(self.active),
            "recent": self.recent_alerts(),
            "config_file": self.cfg.get("_path"),
            "config_error": self.cfg.get("_error"),
        }
