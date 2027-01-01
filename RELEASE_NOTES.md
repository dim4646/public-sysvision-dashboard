**A clear, live picture of your computer, for everyone.**

SysVision is a free program that shows what is happening inside your computer on one
easy screen: processor, memory, drives, graphics card, temperatures, internet, battery
and the apps that use the most power. Plain words and simple colours (green, amber,
red) tell you at a glance if everything is fine. It runs only on your own computer.

## What's new

- **The SysVision icon now always opens the dashboard.** On Ubuntu / Linux, one click
  on the SysVision icon in the applications menu opens the dashboard in your browser.
  If SysVision is not running (for example after **Quit**), the icon starts it first.
  If nothing opens, the reason is written to `~/.local/state/sysvision/open.log`.
- **Windows (from the code):** the desktop shortcut made by `install-autostart-windows.bat`
  now starts SysVision too if it is not running, then opens the dashboard.
- Automatic start at login is unchanged: SysVision runs in the background and does not
  open a window unless you chose `--open-browser`.

### Already using SysVision on Ubuntu?

Open a terminal in the SysVision folder and run:

```bash
git pull
./scripts/install-autostart.sh
```

## How to install

### Windows 10 / 11

1. Under **Assets** below, download **SysVision-Setup-1.3.1.exe**.
2. Double-click it and press **Next** a few times.
3. SysVision opens in your browser. Later, open it from the **Start menu**.

**"Windows protected your PC"?** SysVision is free and not signed with a paid
certificate, so Windows may warn you the first time. Click **More info**, then
**Run anyway**.

### Ubuntu / Linux

Open a terminal and paste:

```bash
git clone https://github.com/dim4646/public-sysvision-dashboard.git
cd public-sysvision-dashboard
./run.sh
```

To start it automatically at every login: `./scripts/install-autostart.sh`

## Learn more

Step-by-step guides for Telegram alerts, history, updates and how to stop SysVision
are in the [README](https://github.com/dim4646/public-sysvision-dashboard#readme).
