# Homelab Watchdog

A monitoring tool for people who run services at home (a game server, a media
server, a web app) on a Linux machine, and want to know who is connecting to
it. It watches the machine's network traffic and, when something looks wrong,
tells you in plain language **what happened, why it matters, and what to do**.

It detects and explains; it never blocks anything.

Senior capstone project, Covenant College, completed December 2026.

---

## How it works

```
Zeek (JSON logs)  →  Python ingester  →  SQLite  →  Nuxt server routes  →  Dashboard
   (watches the        (copies new         (one        (the API)            (in your
    network card)       log lines in)       file)                            browser)
```

- **Zeek** is an existing, widely used network monitor. It writes a log line
  for every connection to or from the machine.
- **The ingester** (`ingester/ingest.py`) reads those logs as they grow and
  stores them in a **SQLite** database file.
- **The web app** (`web/`) reads that database and shows the dashboard.

Everything runs on the one Linux machine you want to watch. You open the
dashboard in a web browser: on that machine, or from your other devices (see
[Opening the dashboard](#opening-the-dashboard)).

---

## What you need

| | Why |
|---|---|
| A Linux machine (tested on Linux Mint) | Zeek runs only on Linux. The dashboard can be *viewed* from any system. |
| [Zeek](https://zeek.org) 8.0, installed and running | Zeek does the actual traffic capture. |
| Python 3 | Runs the ingester. Nothing extra to install: it uses only the standard library. |
| Node.js 20 or newer | Runs the web app. Linux Mint 22's own package is version 18, which is too old: install a newer one from [nodejs.org](https://nodejs.org/en/download) or with [nvm](https://github.com/nvm-sh/nvm). |
| [Tailscale](https://tailscale.com) (optional) | One way to open the dashboard from your other devices, including away from home. |

---

## Install

On the Linux machine, in a terminal:

```bash
git clone https://github.com/maximusmmu/homelab-watchdog.git
cd homelab-watchdog
sudo bash install.sh
```

The installer checks everything it needs, explains each step as it goes, and
asks before changing anything outside this folder. When it finishes, Homelab
Watchdog is running, and it starts again by itself after a reboot.

If something is missing (for example Node.js is too old), it stops and says
exactly what to install. Fix that and run the same command again; running it
twice is always safe.

> **Installed Node.js with nvm?** The installer finds it by itself: it uses
> the newest version in `~/.nvm`, even though `sudo` would normally only see
> the system's older copy. To use a specific Node.js instead, name it:
> `sudo NODE=$(which node) bash install.sh`
>
> The dashboard keeps using the exact version the installer picked. If you
> later remove that version (`nvm uninstall`), run `sudo bash install.sh`
> again so it switches to one you still have.

### Updating

```bash
cd ~/homelab-watchdog
git pull
sudo bash install.sh
```

Your settings and collected data are kept.

### Checking on it

| To | Run |
|---|---|
| See whether it is running | `systemctl status homelab-watchdog-ingest homelab-watchdog-web` |
| Watch the ingester's log | `journalctl -u homelab-watchdog-ingest -f` |
| Stop it | `sudo systemctl stop homelab-watchdog-ingest homelab-watchdog-web` |
| Start it again | `sudo systemctl start homelab-watchdog-ingest homelab-watchdog-web` |
| Remove it | `sudo bash install.sh --uninstall` (your settings and data are kept) |

### Settings

The installer creates `config.json` from `config.example.json`. Most people
never need to change it.

| Setting | Meaning |
|---|---|
| `log_dir` | Where Zeek writes its current logs. The default suits a standard Zeek install. |
| `db_path` | The database file. A plain name like `watchdog.db` means "next to config.json". |
| `poll_interval_seconds` | How often the ingester checks for new log lines. |
| `host_addresses` | Extra addresses that belong to this machine. Its own addresses are found automatically; add one here only if, say, your router forwards a public address to it. |

After changing a setting, run `sudo bash install.sh` again to apply it.

---

## Opening the dashboard

The dashboard has no password of its own. That keeps it simple, but it means
the real question is *who can reach it*. It only answers the Linux machine
itself. From your other devices, reach it through Tailscale or an SSH tunnel,
which both check who you are first.

### With Tailscale

Tailscale shares the dashboard with your own devices only, wherever they are,
including away from home. The installer offers to set it up. To do it later,
run on the Linux machine:

```bash
sudo tailscale serve --bg 3000
```

It prints an address like `https://mint-box.your-tailnet.ts.net`. Open that on
any of your devices that are signed in to Tailscale.

### With an SSH tunnel

If you already connect to the machine with SSH, run this on your laptop and
keep the window open (on Windows, in PowerShell):

```
ssh -N -L 3000:localhost:3000 your-user@your-linux-machine
```

Then open <http://localhost:3000> on the laptop.

### Do not put it on the internet

Do not forward port 3000 on your router, put the machine in your router's
"DMZ", or publish the dashboard through a web server that faces the internet.
Anyone who could open it could see your traffic and dismiss your alerts.

### For testing only: open it to the whole home network

Not recommended, and not offered by the installer. Because the dashboard has
no password, **anyone on your network** (family, guests, smart TVs and other
gadgets, or an intruder that has already joined it) could see your traffic
history and dismiss alerts or mark them "this was me", which hides the very
activity Watchdog is meant to show you. Use it briefly, for example to try the
dashboard from a phone, on a network where you trust everything connected.

1. Add `"dashboard_access": "home-network"` to `config.json`, then run
   `sudo bash install.sh`. It warns you that the testing setting is on and
   prints the address to open (`http://<the Linux machine's address>:3000`).
2. If the `ufw` firewall is on, let home devices through, and nothing else:

   ```bash
   for r in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16; do sudo ufw allow from $r to any port 3000 proto tcp; done
   ```

Even in this mode the dashboard turns away visitors from outside a local
network, in case the machine can be reached from the internet some other way.

**When you are done,** remove the line (or set it to `"this-machine"`), run
`sudo bash install.sh` again, and remove the firewall rules with
`sudo ufw status numbered` and `sudo ufw delete <number>`.

---

## Using the dashboard

At the top, the **sensor line** says when traffic was last recorded; if it
turns amber, Zeek or the ingester has stopped. Below it, four numbers sum up
what has been seen. The rest is in three tabs. A number on a tab means
something there is waiting for you:

| Tab | What it shows | The number on the tab |
|---|---|---|
| **Alerts** | Things worth your attention, each explaining what happened, why it matters and what to do. | Open alerts |
| **Your network** | Every device on your home network this machine has seen. Click a name to rename it; unnamed ones are marked New. | Devices still marked New |
| **From the internet** | Outside addresses that opened connections to this machine in the last 7 days, and which ports they used. | Addresses that appeared since you last opened the tab |

Each alert has these buttons:

- **Dismiss**: you've seen it. If it happens again, you'll get a new alert.
- **This was me** (port scans only): you caused it yourself, for example by
  scanning your own machine to test it. Port scan alerts from that address
  stop until you undo it. The dashboard explains this and asks you to
  confirm first.
- **Show the raw log**: the exact connection records behind the alert.

Addresses you marked "This was me" are listed at the bottom of the Alerts
tab, under **Addresses you marked "This was me"**. **Alert me again** undoes
it. Nothing is ever blocked: those addresses can still connect, they just
don't raise alerts.

### What raises an alert

The ingester checks once a minute.

| Alert | When | Severity |
|---|---|---|
| **Port scan** | One address tries more than 15 different ports on this machine within 5 minutes, and gets no answer or is refused on them | High |
| **New device** | A device appears on your home network that this machine has never seen and you haven't named | Medium |

- A port scan from the same address raises one alert per 30 minutes, not one
  per minute while the scan goes on.
- Each device gets one new-device alert, ever. Naming it in the **Your
  network** tab clears that alert.
- For the first 24 hours after installing, Watchdog is learning which devices
  are normally there, so it raises no new-device alerts. Otherwise it would
  start with one for every device in the house.

The wording of every alert is in `ingester/explanations.py`; the rules that
decide when to raise one are in `ingester/detect.py`.

### Trying it out: set off a port scan alert

From **another device on your network**, scan the Linux machine with
[nmap](https://nmap.org/download). For example, on Windows install nmap
(it includes Npcap), then in PowerShell:

```
nmap -p 1-200 <the Linux machine's address>
```

The alert appears within about a minute and a half: Zeek logs a probe once it
gives up waiting for an answer, and Watchdog checks once a minute.

- Scanning the machine from itself does not work: that traffic never crosses
  the network card Zeek watches.
- To try again, use **Dismiss**, not **This was me** (which would silence your
  device for good), and wait 30 minutes, or scan from a different device.

---

## Loading a saved capture (testing and demos)

The ingester normally follows Zeek's live logs. To load logs Zeek wrote
earlier instead, use `--replay`: it reads the files once from the start, then
exits.

```bash
python3 ingester/ingest.py --config config.json --replay --log-dir ~/captures/scan1
```

If you have a packet capture (`.pcap`) rather than Zeek logs, turn it into
logs first, in an empty folder:

```bash
mkdir ~/captures/scan1 && cd ~/captures/scan1
zeek -C -r ~/scan.pcap LogAscii::use_json=T
```

(`-C` ignores packet checksums, for the reason given under "What the
installer does", step 2.)

Replayed records keep their original times. Anything recorded on an earlier
day will not count toward "today" or "last 24 hours" on the dashboard.

After a replay, the ingester checks the loaded records for alerts straight
away. Detection goes by the times in the records rather than the clock, so a
scan in a capture from last week still raises an alert (dated last week).

---

## Troubleshooting

Start with the installer: run `sudo bash install.sh` again. It re-checks
everything and says what is wrong. Otherwise:

| What you see | What to do |
|---|---|
| The sensor line is amber | Check that Zeek is running (`sudo /opt/zeek/bin/zeekctl status`), then read the ingester's log: `journalctl -u homelab-watchdog-ingest -n 30`. |
| `permission denied reading ...` in the ingester's log | Run the installer again; its step 4 fixes log permissions. |
| `log directory ... does not exist` in the ingester's log | Check `log_dir` in `config.json`. |
| The dashboard says it cannot open the database | The ingester creates it: check that it is running. |
| The page does not load at all | `journalctl -u homelab-watchdog-web -n 30` |
| Your own machine shows up as a device | Add its address to `host_addresses` in `config.json`, then restart the ingester. |
| The dashboard stopped starting after you changed Node.js versions with nvm | Run `sudo bash install.sh` again so it uses a version you still have. |
| Nothing shows up after a reboot | Zeek may not start at boot by itself: `sudo /opt/zeek/bin/zeekctl start`. |
| A port scan raised no alert | Scan from another device, not the Linux machine itself. Check the address isn't listed under "Addresses you marked This was me", and that the same address didn't raise a scan alert in the last 30 minutes. |
| The sensor line says no traffic recently, but Zeek is running | The ingester may be reading the wrong folder. `journalctl -u homelab-watchdog-ingest -n 30` says "does not exist yet" if so; set `log_dir` in `config.json` to `/opt/zeek/logs/current` and run `sudo bash install.sh` again. |

---

## What the installer does

For anyone who wants to understand the setup, or do it by hand. Each step
matches a numbered step in `install.sh`.

1. **Checks prerequisites:** Linux with systemd, Python 3, Node.js 20 or
   newer, and Zeek in `/opt/zeek`. For Node.js it looks, in order, at a
   `NODE=` you give it, the newest version installed with nvm, and the
   system's own. (`sudo` replaces your PATH with a fixed system one, so
   without this step it would only ever find the system's copy.)
2. **Checks Zeek's settings.** `/opt/zeek/share/zeek/site/local.zeek` needs:

   ```
   redef LogAscii::use_json = T;
   redef ignore_checksums = T;
   ```

   The first makes Zeek write one JSON object per line, which the ingester
   reads. The second is needed when Zeek watches the machine it runs on: the
   network card fills in packet checksums after Zeek has seen the packet, so
   Zeek would otherwise discard this machine's own outgoing traffic as
   damaged. After editing, Zeek is restarted with
   `sudo /opt/zeek/bin/zeekctl deploy`.
3. **Creates `config.json`** from `config.example.json`, if it does not exist,
   and checks that `log_dir` contains Zeek's `conn.log`.
4. **Lets your account read Zeek's logs.** Zeek runs as root, so its logs are
   normally root-only. `/opt/zeek/logs/current` is usually a link to Zeek's
   working folder, so the permission goes on the real folder:

   ```bash
   LOGS=$(readlink -f /opt/zeek/logs/current)
   sudo setfacl -R -m u:$USER:rX "$LOGS"
   sudo setfacl -d -m u:$USER:rX "$LOGS"
   ```

   The second command is a "default" permission, inherited by the new log
   files Zeek starts every hour. The tool runs as your account rather than
   root so that the database belongs to you and the dashboard can save to it.
5. **Builds the dashboard:** `cd web && npm ci && npm run build`. `npm ci`
   installs the exact library versions this project was tested with.
6. **Installs two systemd services** from the `systemd/` folder, filling in
   your user name, this folder's path, and the address the dashboard listens
   on (`127.0.0.1`, this machine only, unless the testing setting is on).
   systemd starts them at boot and restarts them if they stop.
7. **Checks** that the ingester is running and the dashboard answers.

To run the two parts by hand instead of as services:

```bash
python3 ingester/ingest.py --config config.json
cd web && HOST=127.0.0.1 PORT=3000 node .output/server/index.mjs
```

---

## Project layout

```
README.md            this file
install.sh           installer: checks, builds, and sets up the services
systemd/             the two service definitions install.sh installs
schema.sql           database tables
config.example.json  settings template (copy to config.json)
ingester/
  ingest.py          reads Zeek's logs into the database, and runs detect.py every minute
  detect.py          the rules that decide when to raise an alert
  explanations.py    the wording of every alert
tests/               python3 -m unittest discover tests
  test_ingest.py     reading Zeek's logs
  test_detect.py     the alert rules
  fixtures/          sample Zeek log lines, including one from a live sensor
web/                 Nuxt 3 app
  server/api/        the API, one file per endpoint
  server/utils/      database access and address checks shared by the API
  server/middleware/ turns away visitors from outside a local network
  pages/index.vue    the dashboard page
  components/        the parts of the page (alert card, device list, ...)
```

## Deliberate limits

- Watches only the machine it runs on, not the whole network.
- Detects and explains; it never blocks traffic.
- Reads connection details (who, when, which port), never the contents of
  encrypted traffic.
- No user accounts or passwords: access is controlled by who can reach the
  dashboard: this machine, or your own devices through Tailscale or SSH.
