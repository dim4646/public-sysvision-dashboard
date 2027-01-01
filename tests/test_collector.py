"""Basic checks that the collector works on this computer."""

import json
import threading
import time
from collections import namedtuple

from sysvision.collector import Collector, _busy_percent


def test_snapshot_has_all_sections():
    c = Collector()
    time.sleep(0.5)
    snap = c.snapshot()
    for key in ("cpu", "memory", "network", "disk_io", "disks", "gpus",
                "temperatures", "fans", "battery", "processes", "uptime_seconds"):
        assert key in snap
    assert 0 <= snap["cpu"]["total"] <= 100
    assert snap["memory"]["total"] > 0
    assert len(snap["cpu"]["per_core"]) >= 1
    json.dumps(snap, default=str)  # must be sendable to the browser


def test_static_info():
    info = Collector().static
    assert info["cpu_logical_cores"] >= 1
    assert info["memory_total"] > 0
    assert info["os"]


def test_processor_use_is_read_from_any_thread():
    """Every web request runs in its own thread; the reading must not restart at 0 in each."""
    c = Collector()
    readings, done = [], threading.Event()

    def read():
        readings.append(c.snapshot()["cpu"]["total"])
        done.wait()  # stay alive, so that no thread id is used twice

    threads = []
    try:
        for _ in range(3):
            end = time.time() + 0.5
            while time.time() < end:  # keep one core busy
                pass
            threads.append(threading.Thread(target=read, daemon=True))
            threads[-1].start()
            while len(readings) < len(threads) and threads[-1].is_alive():
                time.sleep(0.01)
    finally:
        done.set()
    assert len(readings) == 3
    assert all(r > 0 for r in readings), readings


def test_busy_percent():
    T = namedtuple("T", "user system idle")
    assert _busy_percent([T(0, 0, 0), T(5, 5, 5)], [T(1, 1, 2), T(5, 5, 9)]) == [50.0, 0.0]
    assert _busy_percent([T(1, 1, 1)], [T(1, 1, 1)]) == [0.0]  # no time has passed
