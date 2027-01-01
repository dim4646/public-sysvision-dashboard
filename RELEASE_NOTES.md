**A clear, live picture of your computer, for everyone.**

SysVision is a free program that shows what is happening inside your computer on one
easy screen: processor, memory, drives, graphics card, temperatures, internet, battery
and the apps that use the most power. Plain words and simple colours (green, amber,
red) tell you at a glance if everything is fine. It runs only on your own computer.

> **Windows users with version 1.4.0:** 1.4.0 does not open on Windows, so it cannot
> update itself. Please download **SysVision-Setup-1.4.1.exe** by hand from **Assets**
> below and run it. It installs over the old version; you do not need to uninstall first.

## What's new

- **Update now works with one click.** The update banner only appears when there really is
  a new version, the page follows the update and reloads by itself, and if something goes
  wrong it says what and lets you try again.
- **Block a port.** Press **Block** next to a port that is open to the network, and
  **Reopen** to undo it. It asks for the administrator password and warns you before
  blocking a port the system may need.
- **Disk health.** Says in plain words if a disk is healthy, starting to fail or failing.
- **Programs using the internet.** See who is connected now, and on Linux how much each
  program downloads and uploads.
- **Your IP addresses.** The local one and the public one. For the public one SysVision
  asks a small public service; you can turn this off in `config.json`.
- **Fixed on Windows:** SysVision opens again, and processor use shows the real number
  instead of always 0%.
- **Fixed in the charts:** long numbers are no longer cut off.

### Already using SysVision?

**On Windows with 1.4.0:** download and run **SysVision-Setup-1.4.1.exe** by hand, as
explained at the top.

**Everyone else:** click **Update now** in the dashboard (or **Check for updates** at the bottom). If it
stays on "Updating", reload the page, press **Check for updates** at the bottom, then
**Update now** again. From 1.4.1 on this is no longer needed.

## How to install

### Windows 10 / 11

1. Under **Assets** below, download **SysVision-Setup-1.4.1.exe**.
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
