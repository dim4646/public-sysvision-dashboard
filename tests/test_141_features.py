import json
import time

import pytest

from sysvision import diskhealth, firewall, netinfo, traffic

U = "org.freedesktop.UDisks2"


def _scan(port=8080, scope="network", program="web"):
    return {"ports": [{"port": port, "protocol": "TCP", "scope": scope, "addresses": [], "program": program,
                       "known": True}], "network": 1, "local": 0}


@pytest.fixture
def fw(monkeypatch):
    state = {"blocked": set(), "calls": []}
    monkeypatch.setattr(firewall, "supported", lambda: True)
    monkeypatch.setattr(firewall, "is_admin", lambda: True)
    monkeypatch.setattr(firewall, "blocked", lambda: (state["blocked"], True))
    monkeypatch.setattr(firewall, "change", lambda *a: state["calls"].append(a))
    return state


def _wait(blocker):
    for _ in range(100):
        if not blocker.job["busy"]:
            return blocker.job
        time.sleep(0.02)
    raise AssertionError("still busy")


def test_block_and_reopen(fw):
    b = firewall.PortBlocker()
    assert b.request("block", "TCP", 8080, True, firewall.annotate(_scan()))[0] == 202
    assert _wait(b)["ok"] and fw["calls"] == [("block", "TCP", 8080)]
    fw["blocked"].add(("TCP", 8080))
    data = firewall.annotate(_scan())
    assert data["ports"][0]["blocked"] and data["network"] == 0 and data["blocked"] == 1
    assert b.request("reopen", "TCP", 8080, True, data)[0] == 202
    assert _wait(b)["ok"] and fw["calls"][-1] == ("reopen", "TCP", 8080)


def test_blocked_port_stays_listed_when_nothing_uses_it(fw):
    fw["blocked"].add(("UDP", 9999))
    rows = firewall.annotate(_scan())["ports"]
    assert [r["port"] for r in rows if r["blocked"]] == [9999]


def test_only_network_ports_can_be_blocked(fw):
    b = firewall.PortBlocker()
    assert b.request("block", "TCP", 8080, True, firewall.annotate(_scan(scope="local")))[0] == 409
    assert b.request("block", "TCP", 81, True, firewall.annotate(_scan()))[0] == 409
    for bad in ("22; reboot", 0, 70000, True, None):
        assert b.request("block", "TCP", bad, True, firewall.annotate(_scan()))[0] == 400
    assert b.request("block", "tcp; x", 8080, True, firewall.annotate(_scan()))[0] == 400
    assert not fw["calls"]


def test_key_ports_need_a_yes(fw):
    b = firewall.PortBlocker()
    code, answer = b.request("block", "TCP", 22, None, firewall.annotate(_scan(22)))
    assert code == 409 and answer["needs_confirm"] and "SSH" in answer["error"]
    assert firewall.key_warning(53) and firewall.key_warning(2222, "sshd") and not firewall.key_warning(8080, "web")


def test_non_admin_is_told_to_ask(fw, monkeypatch):
    monkeypatch.setattr(firewall, "is_admin", lambda: False)
    code, answer = firewall.PortBlocker().request("block", "TCP", 8080, True, firewall.annotate(_scan()))
    assert code == 403 and "administrator" in answer["error"] and not fw["calls"]


def test_windows_rules():
    rows = [("SysVision-Block-TCP-8080", "v2.31|Action=Block|Active=TRUE|Dir=In|Protocol=6|LPort=8080|"),
            ("SysVision-Block-UDP-53", "v2.31|Action=Block|Active=FALSE|Dir=In|"),
            ("Other", "v2.31|Action=Block|Active=TRUE|")]
    assert firewall.parse_windows_rules(rows) == {("TCP", 8080)}
    assert "New-NetFirewallRule" in firewall.windows_script("block", "TCP", 80)
    assert "New-NetFirewallRule" not in firewall.windows_script("reopen", "TCP", 80)


ATA = {"SmartSupported": True, "SmartEnabled": True, "SmartUpdated": 1, "SmartFailing": False,
       "SmartNumAttributesFailing": 0, "SmartNumBadSectors": 0, "SmartSelftestStatus": "success"}


@pytest.mark.parametrize("change,level", [
    ({}, "ok"), ({"SmartFailing": True}, "bad"), ({"SmartNumAttributesFailing": 1}, "bad"),
    ({"SmartNumBadSectors": 8}, "warn"), ({"SmartSelftestStatus": "error_read"}, "warn"),
    ({"SmartSelftestStatus": "interrupted"}, "ok"), ({"SmartNumBadSectors": -1}, "ok"),
    ({"SmartSupported": False}, "unknown"), ({"SmartEnabled": False}, "unknown"), ({"SmartUpdated": 0}, "unknown")])
def test_ata_health(change, level):
    result = diskhealth.judge_ata({**ATA, **change})
    assert result["level"] == level
    if level == "warn":
        assert "starting to fail" in result["title"] and "Back up" in result["text"]


def test_nvme_health():
    ok = {"SmartUpdated": 1, "SmartCriticalWarning": []}
    assert diskhealth.judge_nvme(ok, {"percent_used": 5})["level"] == "ok"
    assert diskhealth.judge_nvme(ok, {"percent_used": 95})["level"] == "warn"
    assert diskhealth.judge_nvme({**ok, "SmartCriticalWarning": ["readonly"]}, {})["level"] == "bad"
    assert "hot" in diskhealth.judge_nvme({**ok, "SmartCriticalWarning": ["temperature"]}, {})["title"]


def test_udisks_and_windows_lists():
    wrap = lambda d: {k: {"type": "x", "data": v} for k, v in d.items()}  # noqa: E731
    raw = json.dumps({"data": [{
        "/d/a": {f"{U}.Drive": wrap({"Model": "A", "Size": 10}), f"{U}.Drive.Ata": wrap({**ATA, "SmartTemperature": 313.15, "SmartPowerOnSeconds": 7200})},
        "/d/b": {f"{U}.Drive": wrap({"Model": "B", "Size": 10, "ConnectionBus": "usb"})},
        "/d/c": {f"{U}.Drive": wrap({"Model": "C", "Size": 10})},
        "/b/sda": {f"{U}.Block": wrap({"Drive": "/d/a"})}}]})
    a, b, c = diskhealth.parse_udisks(raw)
    assert (a["level"], a["device"], a["temp_c"], a["hours"]) == ("ok", "sda", 40, 2)
    assert b["level"] == "unknown" and "USB" in b["text"]
    assert c["level"] == "unknown" and "administrator" in c["text"]
    win = diskhealth.parse_windows('[{"Name":"X","Size":1,"Health":2,"Bus":11},{"Name":"Y","Size":1,"Health":0,"Bus":7}]')
    assert [d["level"] for d in win] == ["bad", "unknown"]


SS = '''tcp 0 0 192.168.1.5:50000 8.8.8.8:443 users:(("my app",pid=999999,fd=3)) uid:1000 ino:1 sk:a1 cgroup:/x <-> cubic bytes_sent:900 bytes_acked:{up} bytes_received:{down} segs_out:3
tcp 0 0 [2a00::5]:50001 [2606:4700:4700::1111]:443 uid:0 ino:2 sk:b2 cgroup:/system.slice/tor.service <-> cubic bytes_acked:10 bytes_received:20
tcp 0 0 192.168.1.5:50002 192.168.1.9:22 uid:0 sk:c3 <-> cubic bytes_acked:10 bytes_received:20
udp 0 0 192.168.1.5%eth0:50003 1.1.1.1:443 users:(("my app",pid=999999,fd=9)) sk:d4
'''


def test_program_traffic():
    old, new = traffic.parse_ss(SS.format(up=100, down=1000)), traffic.parse_ss(SS.format(up=300, down=5000))
    assert [c["program"] for c in new] == ["my app", "tor", "my app"]  # the local connection is left out
    speeds = traffic.compare({c["id"]: (c["down"], c["up"]) for c in old}, new, 2)
    assert speeds["my app"]["down_bps"] == 2000 and speeds["my app"]["up_bps"] == 100
    assert speeds["my app"]["udp"] and speeds["my app"]["connections"] == 2 and speeds["tor"]["down_bps"] == 0


def test_public_ip(monkeypatch):
    asked = []
    monkeypatch.setattr(netinfo, "local_ip", lambda: "192.168.1.5")
    monkeypatch.setattr(netinfo, "_ask", lambda url: asked.append(url) or "8.8.8.8")
    n = netinfo.NetInfo()
    assert n.get()["public"] == n.get()["public"] == "8.8.8.8" and len(asked) == 1
    assert netinfo.NetInfo(public=False).get()["public"] is None and len(asked) == 1
