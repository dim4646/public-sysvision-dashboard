# SysVision

**A clear, live picture of your computer, for everyone.**

SysVision is a free dashboard that shows everything important about the computer
it runs on: processor, memory, drives, graphics card, temperatures, network,
battery and the apps that use the most power. It updates every second, with
smooth live charts.

It is made for normal people, not only for technicians. Every section uses plain
words ("How hard the brain of your computer is working") and simple colours:

- 🟢 **Green**: all good
- 🟠 **Amber**: working hard or getting full
- 🔴 **Red**: needs attention

At the top, one sentence tells you how your computer is doing right now, for
example *"Your computer is running smoothly"*.

Works on **Linux (Ubuntu and others)** and **Windows 10 / 11**.

---

## What you see

| Section | What it shows |
|---|---|
| **Health summary** | One plain sentence about your computer, how long it has been on, how many programs are running |
| **Four big gauges** | Processor, memory, main drive and temperature (or battery) |
| **Processor activity** | Live chart of the last 2 minutes, processor and memory together |
| **Each processor core** | Every core as its own live bar |
| **Internet & network traffic** | Download and upload speed, live chart |
| **Drive activity** | How fast files are being read and saved |
| **Storage** | Every drive, space used and free |
| **Memory breakdown** | In use, free, total, swap / page file |
| **Graphics card** | Load, video memory, temperature, power and fan (NVIDIA, and AMD on Linux) |
| **Temperatures** | Every sensor with Cool / Warm / Hot labels, plus fan speeds |
| **Network connections** | Wi-Fi and cable connections, IP and MAC address, speed |
| **Power & battery** | Battery level, charging, time left |
| **Top apps** | Apps using the most processor and the most memory |
| **About this computer** | Model, processor, cores, memory, operating system, graphics |

When a computer does not share a reading (for example temperatures on many
Windows PCs), SysVision says so in plain words instead of showing errors.

---

## Install and run

You need **Python 3.8 or newer**. SysVision uses only one extra library,
[psutil](https://pypi.org/project/psutil/).

### Ubuntu / Linux

```bash
git clone https://github.com/dim4646/public-sysvision-dashboard.git
cd public-sysvision-dashboard
./run.sh
```

The first start sets up everything (about a minute). Your browser then opens the
dashboard. If it does not open, go to **http://127.0.0.1:8765** yourself.

If Ubuntu says `venv` is missing, install it once:

```bash
sudo apt install python3-venv
```

### Start automatically on Linux (every time you log in)

Run this once, from inside the project folder:

```bash
./scripts/install-autostart.sh
```

SysVision then runs quietly in the background and starts by itself after every
restart. You also get a **SysVision** icon in your applications menu that opens
the dashboard. No administrator (sudo) password is needed.

- Also open the dashboard window at every login: `./scripts/install-autostart.sh --open-browser`
- Check that it is running: `systemctl --user status sysvision`
- Turn it off again: `./scripts/uninstall-autostart.sh`

### Windows 10 / 11

1. Install Python from [python.org/downloads](https://www.python.org/downloads/).
   During setup, tick **"Add python.exe to PATH"**.
2. Download this project: green **Code** button, then **Download ZIP**, and unzip it.
3. Double-click **`run.bat`**.

The first start sets up everything. Your browser then opens the dashboard.
Keep the black window open while you use SysVision. Close it to stop.

Tip: on Windows, temperature readings are often hidden. Right-click `run.bat` and
choose **Run as administrator** to show more sensors on some computers.

### Manual start (any system)

```bash
python -m pip install -r requirements.txt
python -m sysvision
```

Options:

```text
--port 8765      choose another port
--no-browser     do not open the browser automatically
```

Or install it as a command:

```bash
python -m pip install .
sysvision
```

---

## Privacy and safety

- SysVision runs **only on your own computer**. It listens on `127.0.0.1`, so other
  devices on your network cannot open it.
- **Nothing is sent to the internet.** No accounts, no tracking, no cloud.
- It only **reads** information. It never changes settings, closes apps or
  deletes anything.
- No external web libraries: the dashboard works fully offline.

---

## Graphics cards and sensors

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
`sudo sensors-detect`) can add more temperature sensors.

---

## Project layout

```text
sysvision/
  collector.py     reads the computer information (psutil + system tools)
  server.py        small local web server, only on 127.0.0.1
  __main__.py      start-up: python -m sysvision
  static/          the dashboard page (HTML, CSS, JavaScript, no libraries)
tests/             basic checks (pytest)
run.sh             one-click start for Linux
run.bat            one-click start for Windows
scripts/           start SysVision automatically at login on Linux
```

Run the checks:

```bash
python -m pip install pytest
python -m pytest
```

---

## License

MIT License. See [LICENSE](LICENSE).
