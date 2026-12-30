# SysVision 1.3.0

**A clear, live picture of your computer, for everyone.**

SysVision is a free program that shows what is happening inside your computer on one
easy screen: processor, memory, drives, graphics card, temperatures, internet, battery
and the apps that use the most power. Plain words and simple colours (green, amber,
red) tell you at a glance if everything is fine. It runs only on your own computer.

## What's new

- **Windows installer:** download one file, double-click, press Next. No Python and no administrator password needed.
- **Update button:** SysVision checks once a day for a new version. Click **Update now** and it updates itself, keeping your settings and history.
- **Quit button:** stop SysVision from the dashboard (top right).
- **History:** see how your computer did over the last hour, 24 hours or 7 days.
- **Telegram alerts (optional):** get a message on your phone when the computer gets too hot, a drive or the memory is almost full, the processor is stuck at full power, or the battery is low.
- **Start automatically:** keep SysVision running from the moment you sign in, on Windows and Linux.

## How to install

### Windows 10 / 11

1. Under **Assets** below, download **SysVision-Setup-1.3.0.exe**.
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
