"""Checks for alerts and history, with no Telegram and no real files touched."""

import copy

from sysvision import config
from sysvision.alerts import AlertWatcher
from sysvision.history import History


def snap(cpu=10, mem=40, disk=50, temp=50):
    return {
        "cpu": {"total": cpu}, "memory": {"percent": mem},
        "disks": [{"mount": "/", "percent": disk, "free": 10 * 1024 ** 3}],
        "temperatures": [{"current": temp}], "gpus": [], "battery": None,
        "network": {"down_bps": 1000, "up_bps": 100},
    }


def test_history_saves_and_reads(tmp_path):
    h = History(days=1, path=str(tmp_path / "h.db"))
    h.add(snap(), interval=0)
    h.add(snap(cpu=30), interval=0)
    data = h.query(hours=1)
    assert len(data["rows"]) >= 1
    assert data["columns"][0] == "ts"


def test_alert_fires_once_then_recovers(tmp_path):
    cfg = copy.deepcopy(config.DEFAULTS)
    h = History(days=1, path=str(tmp_path / "h.db"))
    w = AlertWatcher(cfg, h)
    w.check(snap(disk=95))
    w.check(snap(disk=95))          # repeated: no second alert
    assert [a["level"] for a in w.recent_alerts()] == ["warning"]
    w.check(snap(disk=40))          # back to normal
    assert w.recent_alerts()[0]["level"] == "ok"
    assert not w.telegram_ready     # nothing is sent without the user's own token


def test_version_compare():
    from sysvision.updater import parse_version
    assert parse_version("v1.10.0") > parse_version("1.9.9")
    assert parse_version("1.2") == (1, 2, 0)
