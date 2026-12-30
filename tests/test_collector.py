"""Basic checks that the collector works on this computer."""

import json
import time

from sysvision.collector import Collector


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
