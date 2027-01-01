# SysVision

**A clear, live picture of your computer, for everyone.**

SysVision is a free program that shows everything important about your computer
on one screen: processor, memory, drives, graphics card, temperatures, internet,
battery and the apps that use the most power. It updates every second, keeps a
history of the last 7 days, and can send you a Telegram message when something
needs attention.

It is made for normal people, not only for technicians. Every part uses plain
words and simple colours:

- 🟢 **Green**: all good
- 🟠 **Amber**: working hard or getting full
- 🔴 **Red**: needs attention

Works on **Windows 10 / 11** and **Linux (Ubuntu and others)**. Free and open source.

---

## Quick start

### Windows (easiest: the installer)

1. Go to the [latest release](https://github.com/dim4646/public-sysvision-dashboard/releases/latest)
   and download **`SysVision-Setup-x.y.z.exe`** (under *Assets*).
2. Double-click it and press **Next** a few times. Leave **"Start SysVision
   automatically"** ticked if you want history and alerts to keep running.
3. SysVision opens in your browser. Later, open it from the **Start menu**.

No Python, no terminal, no administrator password. To remove it, use
**Settings > Apps > SysVision > Uninstall**.

**"Windows protected your PC"?** SysVision is free and not signed with a paid
certificate, so Windows SmartScreen may warn you the first time. Click
**More info**, then **Run anyway**. You only need to do this once.

### Windows (from the code)

1. Install **Python** from [python.org/downloads](https://www.python.org/downloads/).
   During setup, tick **"Add python.exe to PATH"**.
2. On this page, click the green **Code** button, then **Download ZIP**. Unzip it.
3. Open the folder and double-click **`run.bat`**.

Your browser opens SysVision. Keep the black window open while you use it.

### Ubuntu / Linux

Open a terminal and paste:

```bash
git clone https://github.com/dim4646/public-sysvision-dashboard.git
cd public-sysvision-dashboard
./run.sh
```

Your browser opens SysVision. If it does not, go to **http://127.0.0.1:8765**.

> If Ubuntu says `venv` or `git` is missing, install them once with
> `sudo apt install python3-venv git` and try again.

The first start takes about a minute, because it sets everything up. After that it
starts in seconds.

---

## What you see

| Part | What it shows |
|---|---|
| **Health summary** | One sentence about your computer right now, how long it has been on, how many programs run |
| **Four big gauges** | Processor, memory, main drive and temperature (or battery) |
| **Live charts** | Processor, memory, internet and drive activity over the last 2 minutes |
| **Each processor core** | Every core as its own live bar |
| **Storage** | Every drive, space used and free |
| **Memory breakdown** | In use, free, total, swap / page file |
| **Graphics card** | Load, video memory, temperature, power and fan (NVIDIA, and AMD on Linux) |
| **Temperatures** | Every sensor with Cool / Warm / Hot labels, plus fan speeds |
| **Network connections** | Wi-Fi and cable connections, IP address, speed |
| **Power & battery** | Battery level, charging, time left |
| **Top apps** | Apps using the most processor and the most memory |
| **History** | The last hour, 24 hours or 7 days: average and busiest moment, hottest temperature, internet used, with charts |
| **Open ports** | Which programs keep a door (port) open, in plain words, and whether other devices on your network can reach it (red) or only this computer (green) |
| **Using the internet** | Which programs are connected to the internet now, and how much they use (amounts on Linux) |
| **Disk health** | If a disk is healthy, starting to fail or failing, in plain words |
| **IP addresses** | Your address on your own network and on the internet |
| **Alerts** | Your alert limits and the latest alerts |
| **Updates** | A banner with an Update button when a new version is out |
| **About this computer** | Model, processor, cores, memory, operating system, graphics |

### Open ports

A port is a door that a program keeps open so others can connect to it. For each
one, SysVision shows the number, the program that opened it and what it usually is
(for example *Remote login (SSH)* or *Printing*).

- **Open to the network** (red): other devices on your network can try to connect.
  Check that you know the program. This is usually not the whole internet: your
  router and firewall normally block that.
- **This computer only** (green): only programs on this computer can use it. Safe.

Some system programs hide their names unless SysVision runs with administrator
rights; they show as *Unknown*.

**Block a port:** press **Block** next to a port that is open to the network and confirm.
Other devices can then no longer connect to it. The program keeps running, this computer
can still use it, and the block stays after a restart. Containers and virtual machines on
this computer count as other devices.

- Your system asks for the administrator password (Ubuntu) or shows the administrator
  window (Windows). SysVision never sees the password. If your account is not an
  administrator, ask your administrator to do it.
- SysVision warns you first when the system may need the port, for example SSH or DNS.
- To undo it, open the **Blocked** tab and press **Reopen**.
- **Before you remove SysVision, reopen your blocked ports.** Blocks stay in the firewall.
  To remove them by hand on Linux:
  `sudo systemctl disable --now sysvision-ports && sudo rm -r /etc/sysvision /etc/systemd/system/sysvision-ports.service`.
  On Windows, delete the rules named *SysVision: block …* in Windows Defender Firewall.

### Disk health

Under **Storage**, each disk says in plain words if it is healthy, starting to fail or
failing. SysVision uses the disk's own checks (SMART). On Linux this needs no
administrator rights when the UDisks2 service is there (standard on Ubuntu). If a disk's
health cannot be read, as with most USB sticks, SysVision says so. A healthy disk can
still fail without warning, so always keep a backup.

### Programs using the internet

Shows which programs are connected to the internet and, on Linux, how much each one
downloads and uploads now. Many videos and calls use connections (UDP) that Linux does not
count per program; their amount is shown as *Everything else*. On Windows, amounts per
program need administrator rights, so the list only shows who is connected.

### Your IP addresses

Under **Network connections** you see the local address (on your own network) and the
public address (what websites see).

When a computer does not share a reading (for example temperatures on many
Windows PCs), SysVision says so in plain words instead of showing errors.

---

## Start SysVision automatically

Want SysVision always running, so the history and alerts never stop? Do this once.

**Windows installer:** tick *Start SysVision automatically* during setup (or run
the installer again to change it).

**Windows from the code:** open the `scripts` folder and double-click
**`install-autostart-windows.bat`**. SysVision then starts in the background every
time you sign in, and you get a **SysVision** shortcut on your desktop. Click it to
open the dashboard: it starts SysVision first if it is not running.
To undo it, double-click `uninstall-autostart-windows.bat`.

**Ubuntu / Linux:** from inside the project folder, run:

```bash
./scripts/install-autostart.sh
```

SysVision then runs in the background after every restart, and you get a
**SysVision** icon in your applications menu. No sudo password needed.

Click the **SysVision** icon and the dashboard opens in your browser. If SysVision
is not running (for example after **Quit**), the icon starts it first and then opens
the dashboard. If nothing opens, the reason is written to
`~/.local/state/sysvision/open.log`.

Updating with the **Update now** button also updates the icon. If you update with
`git pull` yourself, restart SysVision (`systemctl --user restart sysvision`) or run
`./scripts/install-autostart.sh` again.

- Also open the dashboard window at every login: `./scripts/install-autostart.sh --open-browser`
- Check that it is running: `systemctl --user status sysvision`
- Turn it off again: `./scripts/uninstall-autostart.sh`

---

## How to stop SysVision

- **Easiest:** click **Quit** at the top right of the dashboard, then **Stop SysVision**.
  Closing the browser tab does not stop it: SysVision keeps running in the
  background so the history and alerts continue.
- **Started with `run.sh` or `run.bat`:** press **Ctrl+C** in its window, or close
  that window.
- **Linux autostart:** `systemctl --user stop sysvision`
  (it starts again at your next login; to stop that too, run
  `./scripts/uninstall-autostart.sh`).
- **Windows:** right-click the taskbar, open **Task Manager**, find **SysVision**
  (or **pythonw** if you run it from the code) and choose **End task**.

Quit stops SysVision until you open it again (click the SysVision icon or shortcut). Automatic start stays on.

---

## Telegram alerts (optional)

SysVision can send a message to your phone when:

- the processor or graphics card gets too hot (over 85 °C)
- a drive is almost full (over 90%)
- memory is almost full (over 90%)
- the processor is stuck at full power (over 95% for 5 minutes)
- the battery is low (under 15%, not charging)

It sends one message per problem, repeats it at most once an hour, and tells you
when things are back to normal. Alerts are **off until you add your own Telegram
bot**. Nothing is sent anywhere else.

### Set it up (about 5 minutes)

1. **Make your bot.** In Telegram, search for **@BotFather**, start a chat and send
   `/newbot`. Choose a name. BotFather gives you a **token** that looks like
   `123456789:ABCdefGh...`. Keep it private, like a password.
2. **Say hello to your bot.** Open the link BotFather gives you and press **Start**,
   so your bot is allowed to message you.
3. **Find your chat id.** In Telegram, search for **@userinfobot** and press
   **Start**. It replies with your **Id**, a number like `987654321`.
4. **Add them to SysVision.** In the SysVision folder, make a copy of
   `config.example.json` and name the copy **`config.json`**. With the Windows
   installer, put `config.json` in `%APPDATA%\SysVision\` (paste that into the
   File Explorer address bar; make the folder if it is missing). Open it with any
   text editor (Notepad on Windows, Text Editor on Ubuntu) and paste your token and
   chat id between the quotes:

   ```json
   "telegram": {
     "bot_token": "123456789:ABCdefGh...",
     "chat_id": "987654321"
   }
   ```

5. **Test it.** Run this in the SysVision folder. You should get a message at once.

   Windows installer: restart SysVision; the **Alerts** part shows *Telegram on*.
   Windows from the code: `.venv\Scripts\python.exe -m sysvision --test-telegram`
   Linux: `./.venv/bin/python -m sysvision --test-telegram`

6. **Restart SysVision** (close it and start it again, or restart the computer if
   you use autostart). The **Alerts** part of the dashboard now says *Telegram on*.

Your `config.json` stays on your computer. It is listed in `.gitignore`, so it is
never uploaded if you share or change the code.

### Change the limits

All limits are in `config.json` under `"alerts"`, for example `"disk_percent": 90`.
Change a number, save the file and restart SysVision. Set `"enabled": false` to turn
alerts off.

Advanced: instead of `config.json`, you can use the environment variables
`SYSVISION_TELEGRAM_TOKEN` and `SYSVISION_TELEGRAM_CHAT_ID`, or point
`SYSVISION_CONFIG` to a settings file somewhere else. SysVision also looks for
`~/.config/sysvision/config.json` on Linux and `%APPDATA%\SysVision\config.json` on Windows.

---

## History

SysVision saves one averaged reading every minute and keeps the last 7 days. The
history keeps growing only while SysVision is running, so use autostart if you want
a complete record.

It is stored in a small file on your own computer:

- Linux: `~/.local/share/sysvision/history.db`
- Windows: `%LOCALAPPDATA%\SysVision\history.db`

Change how long it is kept with `"days"` under `"history"` in `config.json`, or
turn it off with `"enabled": false`.

---

## Updates

SysVision checks GitHub once a day for a new version. When one is out, a banner
appears at the top of the dashboard with an **Update now** button. Nothing changes
until you click it.

One click downloads the new version, keeps your `config.json` and your history,
and restarts SysVision. The page reloads by itself after about a minute.

- If you used the Windows installer, it downloads the new installer and runs it.
- If you installed with `git clone`, the update runs `git pull`. If you made the
  SysVision icon with `install-autostart.sh`, the new version also updates the icon.
- If you downloaded the ZIP, it downloads the new release from GitHub and replaces
  the program files.

You can also check by hand: click **Check for updates** at the bottom of the
dashboard. To turn the daily check off, set `"check": false` under `"updates"` in
`config.json`.

---

## Privacy and safety

- SysVision runs **only on your own computer**. It listens on `127.0.0.1`, so other
  devices on your network cannot open it.
- **Nothing is sent to the internet**, except Telegram alerts if you set them up
  yourself, a daily check on GitHub for a new version, and a question to a public service
  (ipify.org, or icanhazip.com / checkip.amazonaws.com if it does not answer) for your
  public IP address while the dashboard is open. To turn the last one off, set
  `"public_ip": false` under `"network"` in `config.json`.
  No accounts, no tracking, no cloud.
- It only **reads** information, with one exception: when you press **Block** or
  **Reopen** on a port and give the administrator password, it changes its own firewall
  rule for that port. It never touches other firewall rules, closes apps or deletes your
  files. SysVision itself never runs with administrator rights.
- The dashboard has no external web libraries and works fully offline.

---

## Sensors and graphics cards

| Reading | Linux | Windows |
|---|---|---|
| Processor, memory, drives, network, apps | ✅ | ✅ |
| Battery | ✅ | ✅ |
| Temperatures | ✅ (most computers) | ⚠️ Some computers only, often needs administrator |
| Fan speeds | ✅ (when the motherboard reports them) | ❌ |
| NVIDIA graphics card (live) | ✅ with the NVIDIA driver | ✅ with the NVIDIA driver |
| AMD graphics card (live) | ✅ | Name only |
| Intel graphics | Name only | Name only |

On Linux, installing `lm-sensors` (`sudo apt install lm-sensors`, then
`sudo sensors-detect`) can add more temperature sensors. On Windows, right-click
`run.bat` and choose **Run as administrator** to show more sensors on some computers.

---

## For developers

Manual start:

```bash
python -m pip install -r requirements.txt
python -m sysvision
```

Options:

```text
--port 8765        choose another port
--no-browser       do not open the browser automatically
--no-history       do not save history
--test-telegram    send one Telegram test message and exit
```

Install it as a command with `python -m pip install .`, then run `sysvision`.

Project layout:

```text
sysvision/
  collector.py     reads the computer information (psutil + system tools)
  history.py       saves readings to a local SQLite file
  alerts.py        checks the limits and sends Telegram messages
  config.py        reads config.json and environment variables
  ports.py         finds open ports and the programs behind them (read-only)
  firewall.py      blocks and reopens a port, with the administrator password
  diskhealth.py    disk health in plain words
  traffic.py       which programs are using the internet
  netinfo.py       local and public IP address
  launcher.py      keeps the SysVision icon up to date after an update
  updater.py       checks GitHub for new versions and installs them on request
  server.py        small local web server, only on 127.0.0.1
  __main__.py      start-up: python -m sysvision
  static/          the dashboard page (HTML, CSS, JavaScript, no libraries)
scripts/           start SysVision automatically (Linux and Windows);
                   open-sysvision.sh is what the Linux icon runs
installer/         Windows installer (PyInstaller + Inno Setup), built by GitHub Actions
tests/             checks (pytest)
config.example.json  copy to config.json for alerts and history settings
run.sh / run.bat   one-click start
```

Run the checks:

```bash
python -m pip install pytest
python -m pytest
```

Contributions and ideas are welcome: open an issue or a pull request.

---

## License

MIT License. See [LICENSE](LICENSE).

---

SysVision is made by [ProSecure Technology](https://prosecuretechnology.com.au), Gold Coast, Queensland.
