import os
import socket

from sysvision import launcher, ports


def test_scope():
    assert ports._scope("127.0.0.1") == "local"
    assert ports._scope("::1") == "local"
    assert ports._scope("::ffff:127.0.0.1") == "local"
    assert ports._scope("0.0.0.0") == "network"
    assert ports._scope("::") == "network"
    assert ports._scope("192.168.1.20") == "network"
    assert ports._scope("fe80::1%eth0") == "network"


def test_scan_finds_a_listening_port():
    local = socket.socket()
    local.bind(("127.0.0.1", 0))
    local.listen()
    net = socket.socket()
    net.bind(("0.0.0.0", 0))
    net.listen()
    try:
        data = ports.scan()
        by_port = {p["port"]: p for p in data["ports"] if p["protocol"] == "TCP"}
        assert by_port[local.getsockname()[1]]["scope"] == "local"
        assert by_port[net.getsockname()[1]]["scope"] == "network"
        assert by_port[net.getsockname()[1]]["program"]  # our own process is always named
        assert data["network"] >= 1 and data["local"] >= 1
    finally:
        local.close()
        net.close()


def test_describe():
    assert "SSH" in ports._describe(22, "sshd")
    assert ports._describe(8765, "python3").startswith("Python program")
    assert "Docker" in ports._describe(9000, "docker-proxy")
    assert ports._describe(65000, "") == ""


def test_linux_icon_refresh(tmp_path, monkeypatch):
    if not os.name == "posix":
        return
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    # Nothing installed: nothing is created.
    assert launcher._linux() == []
    assert not (tmp_path / "data").exists()
    apps = tmp_path / "data" / "applications"
    apps.mkdir(parents=True)
    old = apps / "sysvision.desktop"
    old.write_text("[Desktop Entry]\nName=SysVision\nExec=xdg-open http://127.0.0.1:8765/\n")
    assert launcher._linux() == [str(old)]
    assert "open-sysvision.sh" in old.read_text()
    assert launcher._linux() == []  # already up to date
