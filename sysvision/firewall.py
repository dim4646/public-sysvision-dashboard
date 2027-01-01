"""Block a port for other devices, and reopen it, when the user asks.

Nothing here runs without a click and the administrator password. SysVision itself
never has administrator rights: one small fixed command gets them, through the normal
system window (polkit on Linux, UAC on Windows), and then ends.

- Linux: rules live in their own nftables table ("inet sysvision"), so other firewall
  rules are never touched. A small system service puts them back after a restart.
- Windows: one Windows Firewall rule per port, named "SysVision-Block-TCP-1234".

The program behind the port keeps running, and this computer can still use it.
"""

from __future__ import annotations

import base64
import os
import re
import subprocess
import sys
import threading

IS_WINDOWS = sys.platform.startswith("win")
IS_LINUX = sys.platform.startswith("linux")
LIST_FILE = "/etc/sysvision/blocked-ports"
SERVICE = "sysvision-ports.service"
ADMIN_GROUPS = ("sudo", "wheel", "admin")
PROMPT_SECONDS = 180  # how long the password window may stay open

ASK_ADMIN = ("Your account is not an administrator on this computer. "
             "Ask your administrator to do this for you.")

# What can go wrong when a port that the system needs is blocked.
KEY_PORTS = {
    22: "This is remote login (SSH). If you or someone else manages this computer from another device, that connection will be cut.",
    53: "This is name lookup (DNS). Devices, virtual machines or containers that use this computer to find websites will lose the internet.",
    67: "This hands out network addresses (DHCP). Devices or virtual machines that get their address from this computer may lose their connection.",
    68: "This computer may use it to get its own network address (DHCP). Blocking it can break your connection.",
    123: "This keeps clocks correct (NTP). Devices that take the time from this computer will stop getting it.",
    135: "Windows uses this for its own remote services (RPC). Some Windows or company network features can stop working.",
    139: "This is Windows file sharing. Other devices will lose the folders and printers shared from this computer.",
    445: "This is file and printer sharing (SMB). Other devices will lose the folders and printers shared from this computer.",
    500: "This is used by VPN connections (IPsec). Your VPN may stop working.",
    546: "This computer may use it to get its own network address (DHCPv6). Blocking it can break your connection.",
    3389: "This is Remote Desktop. If you use this computer from another device, that connection will be cut.",
    4500: "This is used by VPN connections (IPsec). Your VPN may stop working.",
    5353: "This helps devices find each other. Printers, TVs and speakers may stop appearing.",
    9993: "This is usually ZeroTier (VPN). Your private network may stop working.",
    41641: "This is usually Tailscale (VPN). Your private network may become slow or stop working.",
    51820: "This is usually WireGuard (VPN). Your VPN may stop working.",
}
KEY_PROGRAMS = {
    "sshd": KEY_PORTS[22],
    "systemd-resolved": KEY_PORTS[53], "systemd-resolve": KEY_PORTS[53], "dnsmasq": KEY_PORTS[53],
    "tailscaled": KEY_PORTS[41641], "zerotier-one": KEY_PORTS[9993],
}
WINDOWS_SYSTEM = {"system", "svchost.exe", "lsass.exe", "services.exe", "wininit.exe", "spoolsv.exe"}


def key_warning(port: int, program: str = "") -> str:
    """Plain warning if this port matters to the system, otherwise an empty text."""
    name = (program or "").lower()
    if port in KEY_PORTS:
        return KEY_PORTS[port]
    if name in KEY_PROGRAMS:
        return KEY_PROGRAMS[name]
    if name in WINDOWS_SYSTEM:
        return "Windows itself opened this port. Blocking it can stop some Windows or company network features."
    return ""


# ---- Linux ----

# Runs as root with three checked values: block|reopen, tcp|udp, port number.
# It is passed as text, so no file that a normal user could change ever runs as root.
#
# "prerouting" (not "input") so that ports published by Docker are blocked too. It runs
# before Docker redirects them (priority -150 is before -100).
LINUX_SCRIPT = r"""
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin; export PATH; umask 022
action=$1; proto=$2; port=$3
case "$action" in block|reopen) ;; *) exit 20 ;; esac
case "$proto" in tcp|udp) ;; *) exit 20 ;; esac
case "$port" in ''|0*|*[!0-9]*|??????*) exit 20 ;; esac
[ "$port" -le 65535 ] || exit 20
command -v nft >/dev/null || exit 21
command -v systemctl >/dev/null || exit 22
NFT=$(command -v nft)
DIR=/etc/sysvision; LIST=$DIR/blocked-ports; RULES=$DIR/blocked-ports.nft
UNIT=/etc/systemd/system/sysvision-ports.service
mkdir -p "$DIR"; chmod 755 "$DIR"
TMP=$(mktemp -d "$DIR/.new.XXXXXX"); trap 'rm -rf "$TMP"' EXIT
OLD=$TMP/old; NEW=$TMP/list; : >"$OLD"
[ ! -f "$LIST" ] || grep -E '^(tcp|udp) [1-9][0-9]{0,4}$' "$LIST" >"$OLD" || true
grep -vxF "$proto $port" "$OLD" >"$NEW" || true
[ "$action" = reopen ] || echo "$proto $port" >>"$NEW"
sort -u -o "$NEW" "$NEW"

remove_all() {
  systemctl disable --now sysvision-ports.service >/dev/null 2>&1 || true
  nft delete table inet sysvision 2>/dev/null || true
  rm -f "$UNIT" "$LIST" "$RULES"
  systemctl daemon-reload || true
}
write_rules() {
  echo '# Made by SysVision. Use the Reopen button in SysVision to change it.'
  echo 'table inet sysvision {}'
  echo 'delete table inet sysvision'
  echo 'table inet sysvision {'
  echo '  chain blocked {'
  echo '    type filter hook prerouting priority -150; policy accept;'
  echo '    iifname "lo" accept'
  echo '    ct direction reply accept'
  while read -r pr po; do
    echo "    fib daddr type { local, broadcast, multicast } $pr dport $po counter drop"
  done <"$1"
  echo '  }'
  echo '}'
}
apply() {
  [ -s "$1" ] || { remove_all; return 0; }
  write_rules "$1" >"$TMP/rules"
  nft -c -f "$TMP/rules" || return 1
  cat >"$TMP/unit" <<UNITFILE
[Unit]
Description=Ports blocked with SysVision
Wants=network-pre.target
Before=network-pre.target
After=nftables.service
PartOf=nftables.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=$NFT -f $RULES
ExecReload=$NFT -f $RULES
ExecStop=-$NFT delete table inet sysvision

[Install]
WantedBy=multi-user.target
UNITFILE
  mv "$TMP/rules" "$RULES"; mv "$TMP/unit" "$UNIT"; cp "$1" "$LIST.tmp"; mv "$LIST.tmp" "$LIST"
  systemctl daemon-reload || return 1
  systemctl enable sysvision-ports.service >/dev/null 2>&1 || return 1
  systemctl reload-or-restart sysvision-ports.service || return 1
  nft list table inet sysvision >/dev/null || return 1
}
apply "$NEW" && ok=1 || ok=0
if [ "$ok" = 0 ]; then apply "$OLD" || true; exit 23; fi
rm -rf "$TMP"; rmdir "$DIR" 2>/dev/null || true
"""


def _linux_blocked() -> tuple[set, bool]:
    """(blocked ports, whether the rules are loaded). Readable without admin rights."""
    try:
        with open(LIST_FILE, encoding="utf-8") as fh:
            found = {(m[1].upper(), int(m[2])) for m in
                     (re.match(r"(tcp|udp) (\d{1,5})$", line.strip()) for line in fh) if m}
    except OSError:
        return set(), True
    try:
        active = subprocess.run(["systemctl", "is-active", "--quiet", SERVICE], timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        active = False
    return found, active


def _linux_is_admin() -> bool:
    import grp
    import pwd

    if os.geteuid() == 0:
        return True
    try:
        me = pwd.getpwuid(os.getuid())
        names = set()
        for gid in os.getgrouplist(me.pw_name, me.pw_gid):
            try:
                names.add(grp.getgrgid(gid).gr_name)
            except KeyError:
                continue
        return bool(names & set(ADMIN_GROUPS))
    except (KeyError, OSError):
        return False


def _linux_change(action: str, proto: str, port: int) -> None:
    cmd = ["/bin/sh", "-c", LINUX_SCRIPT, "sysvision-ports", action, proto.lower(), str(port)]
    if os.geteuid() != 0:
        if not os.path.exists("/usr/bin/pkexec"):
            raise RuntimeError("The system password window (pkexec) is not installed on this computer.")
        cmd = ["/usr/bin/pkexec", "--disable-internal-agent", *cmd]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=PROMPT_SECONDS,
                             stdin=subprocess.DEVNULL, cwd="/")
    except subprocess.TimeoutExpired:
        raise RuntimeError("No password was given in time. Nothing was changed.") from None
    if out.returncode == 0:
        return
    print(f"Port change failed ({out.returncode}): {out.stderr.strip()[-500:]}")
    raise RuntimeError({
        126: "Cancelled. Nothing was changed.",
        127: "The password was not accepted, or the password window could not open. Nothing was changed.",
        21: "The Linux firewall tool (nftables) is not installed. Ask your administrator to install it.",
        22: "This Linux does not use systemd, so SysVision cannot keep the port blocked. Nothing was changed.",
    }.get(out.returncode, "The firewall did not accept the change. Your earlier blocks were kept."))


# ---- Windows ----

_FW_KEY = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
_RULE = re.compile(r"SysVision-Block-(TCP|UDP)-(\d{1,5})$")


def parse_windows_rules(values) -> set:
    """(name, data) pairs of the firewall's registry list -> ports SysVision blocked."""
    found = set()
    for name, data in values:
        m = _RULE.match(name)
        parts = str(data).split("|")
        if m and "Active=TRUE" in parts and "Action=Block" in parts:
            found.add((m[1], int(m[2])))
    return found


def _windows_blocked() -> tuple[set, bool]:
    import winreg

    values, on = [], True
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _FW_KEY + r"\FirewallRules") as key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                name, data, _ = winreg.EnumValue(key, i)
                values.append((name, data))
    except OSError:
        pass
    found = parse_windows_rules(values)
    return found, (_windows_firewall_on() if found else on)


def _windows_firewall_on() -> bool:
    import winreg

    for profile in ("StandardProfile", "PublicProfile", "DomainProfile"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _FW_KEY + "\\" + profile) as key:
                if winreg.QueryValueEx(key, "EnableFirewall")[0] == 0:
                    return False
        except OSError:
            continue
    return True


def _windows_is_admin() -> bool:
    """True for an administrator account, even though SysVision runs without those rights."""
    import ctypes
    from ctypes import wintypes

    if ctypes.windll.shell32.IsUserAnAdmin():
        return True
    kernel32, advapi32 = ctypes.WinDLL("kernel32"), ctypes.WinDLL("advapi32")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                             wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
        return False
    try:
        kind, size = wintypes.DWORD(), wintypes.DWORD()
        ok = advapi32.GetTokenInformation(token, 18, ctypes.byref(kind), 4, ctypes.byref(size))
        return bool(ok) and kind.value == 3  # TokenElevationTypeLimited: admin, not elevated
    finally:
        kernel32.CloseHandle(token)


def windows_script(action: str, proto: str, port: int) -> str:
    name = f"SysVision-Block-{proto}-{port}"
    lines = ["$ErrorActionPreference='Stop'", "try {",
             f"Get-NetFirewallRule -Name '{name}' -ErrorAction SilentlyContinue | Remove-NetFirewallRule"]
    if action == "block":
        lines.append(f"New-NetFirewallRule -Name '{name}' -DisplayName 'SysVision: block {proto} {port}' "
                     f"-Group 'SysVision' -Direction Inbound -Action Block -Protocol {proto} "
                     f"-LocalPort {port} -Profile Any | Out-Null")
    return "\n".join([*lines, "exit 0", "} catch { exit 23 }"])


def _windows_change(action: str, proto: str, port: int) -> None:
    import ctypes
    from ctypes import wintypes

    if action == "block" and not _windows_firewall_on():
        raise RuntimeError("Windows Firewall is turned off, so a block would do nothing. Turn it on first.")

    class Info(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("fMask", wintypes.ULONG), ("hwnd", wintypes.HWND),
                    ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
                    ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
                    ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                    ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR),
                    ("hkeyClass", wintypes.HKEY), ("dwHotKey", wintypes.DWORD),
                    ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32")
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(Info)]
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    system = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    code = base64.b64encode(windows_script(action, proto, port).encode("utf-16-le")).decode()
    run = Info()
    run.cbSize = ctypes.sizeof(Info)
    run.fMask = 0x40 | 0x100  # keep the process handle, wait for the window to be handled
    run.lpVerb = "runas"  # shows the UAC window
    run.lpFile = os.path.join(system, "WindowsPowerShell", "v1.0", "powershell.exe")
    run.lpParameters = f"-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -EncodedCommand {code}"
    run.lpDirectory = system
    if not shell32.ShellExecuteExW(ctypes.byref(run)):
        if ctypes.get_last_error() == 1223:
            raise RuntimeError("Cancelled. Nothing was changed.")
        raise RuntimeError("Windows could not open the administrator window. Nothing was changed.")
    try:
        if kernel32.WaitForSingleObject(run.hProcess, 60000) != 0:
            raise RuntimeError("Windows Firewall did not answer in time. Look at the list again in a minute.")
        result = wintypes.DWORD()
        kernel32.GetExitCodeProcess(run.hProcess, ctypes.byref(result))
    finally:
        kernel32.CloseHandle(run.hProcess)
    if result.value != 0:
        raise RuntimeError("Windows Firewall did not accept the change.")


# ---- used by the dashboard ----

def supported() -> bool:
    return IS_LINUX or IS_WINDOWS


def blocked() -> tuple[set, bool]:
    if IS_LINUX:
        return _linux_blocked()
    if IS_WINDOWS:
        return _windows_blocked()
    return set(), True


def is_admin() -> bool:
    return _windows_is_admin() if IS_WINDOWS else _linux_is_admin()


def change(action: str, proto: str, port: int) -> None:
    (_windows_change if IS_WINDOWS else _linux_change)(action, proto, port)


def annotate(data: dict) -> dict:
    """Add the block state to a port scan, including blocked ports nobody uses right now."""
    from .ports import KNOWN_PORTS

    data = dict(data)
    off, active = blocked()
    rows, seen = [], set()
    for row in data["ports"]:
        row = dict(row)
        key = (row["protocol"], row["port"])
        row["blocked"] = row["scope"] == "network" and key in off
        if row["scope"] == "network":
            row["warning"] = key_warning(row["port"], row["program"])
            seen.add(key)
        rows.append(row)
    for proto, port in sorted(off - seen):
        rows.append({"port": port, "protocol": proto, "scope": "network", "addresses": [], "program": "",
                     "path": "", "user": "", "pid": None, "known": True, "idle": True, "blocked": True,
                     "description": KNOWN_PORTS.get(port, ""), "warning": ""})
    data["ports"] = rows
    data["blocked"] = len(off)
    data["blocks_active"] = active
    if active:
        data["network"] = sum(1 for r in rows if r["scope"] == "network" and not r["blocked"])
    data["can_block"] = supported()
    return data


class PortBlocker:
    """One change at a time. The page asks for the result while the password window is open."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.job: dict = {"busy": False, "id": 0, "message": "", "ok": None}

    def request(self, action, proto, port, confirmed, scan) -> tuple[int, dict]:
        if not supported():
            return 400, {"error": "Blocking ports works on Linux and Windows only."}
        if action not in ("block", "reopen") or proto not in ("TCP", "UDP") \
                or type(port) is not int or not 1 <= port <= 65535:
            return 400, {"error": "That is not a valid port."}
        rows = [r for r in scan["ports"] if r["scope"] == "network" and r["protocol"] == proto and r["port"] == port]
        if action == "block":
            if not any(not r.get("idle") for r in rows):
                return 409, {"error": f"Port {port} is not open to the network any more."}
            warning = next((r["warning"] for r in rows if r.get("warning")), "")
            if warning and confirmed is not True:
                return 409, {"error": warning, "needs_confirm": True}
        elif not any(r["blocked"] for r in rows):
            return 409, {"error": f"Port {port} is not blocked by SysVision."}
        if not is_admin():
            return 403, {"error": ASK_ADMIN}
        with self._lock:
            if self.job["busy"]:
                return 409, {"error": "Another change is waiting for the administrator password."}
            self.job = {"busy": True, "id": self.job["id"] + 1, "message": "", "ok": None,
                        "action": action, "protocol": proto, "port": port}
        threading.Thread(target=self._run, args=(action, proto, port), daemon=True).start()
        return 202, self.job

    def _run(self, action: str, proto: str, port: int) -> None:
        try:
            change(action, proto, port)
            ok = True
            text = (f"Port {port} ({proto}) is now blocked for other devices. You can reopen it under Blocked."
                    if action == "block" else f"Port {port} ({proto}) is open again.")
        except Exception as exc:  # noqa: BLE001 - always tell the user how it ended
            ok, text = False, str(exc) or "The change did not work."
        self.job = {**self.job, "busy": False, "ok": ok, "message": text}
