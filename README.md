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
| Node.js 20 or newer | Runs the web app. Check with `node --version`; newer versions are at [nodejs.org](https://nodejs.org/en/download). |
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

> Installed Node.js with **nvm**? `sudo` cannot see it, so tell the installer
> where it is: `sudo NODE=$(which node) bash install.sh`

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
| `dashboard_access` | Who can open the dashboard: `"this-machine"` (the default) or `"home-network"`. See [Opening the dashboard](#opening-the-dashboard). |

After changing a setting, run `sudo bash install.sh` again to apply it.

---

## Opening the dashboard

The dashboard has no password of its own. That keeps it simple, but it means
the real question is *who can reach it*. You choose with the
`dashboard_access` setting; the installer explains the two choices and asks
the first time it runs.

| | `this-machine` (default) | `home-network` |
|---|---|---|
| Who can open it | Only the Linux machine itself, plus whatever you set up below | Any device connected to your home network |
| How you open it | Tailscale or an SSH tunnel from your other devices | `http://<the Linux machine's address>:3000` in any browser at home |
| The catch | One extra step to view it from your laptop | Everyone on your network (family, guests, smart TVs and other gadgets) can see your traffic history, and dismiss alerts or mark them "this was me" |
| Good for | Shared households, networks with guests, or when you are not sure | A network where you trust everything connected to it |

Neither choice makes the dashboard reachable from the internet. In
`home-network` mode it also checks every visitor's address itself and turns
away anything that is not on a local network, in case the machine can be
reached from the internet some other way (see below).

To switch, change `dashboard_access` in `config.json` and run
`sudo bash install.sh` again. If your firewall (`ufw`) is on, the installer
offers to let home devices through to port 3000, and nothing else.

### From your home network (`home-network` mode)

Open `http://<the Linux machine's address>:3000` on any device at home. The
installer prints the exact address when it finishes; you can also find it with
`ip -br addr` on the Linux machine.

### With Tailscale (either mode)

Tailscale shares the dashboard with your own devices only, wherever they are,
including away from home. The installer offers to set it up. To do it later,
run on the Linux machine:

```bash
sudo tailscale serve --bg 3000
```

It prints an address like `https://mint-box.your-tailnet.ts.net`. Open that on
any of your devices that are signed in to Tailscale.

### With an SSH tunnel (either mode)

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

---

## Using the dashboard

- **The sensor line** at the top says when traffic was last recorded. If it
  turns amber, Zeek or the ingester has stopped.
- **Alerts** each explain what happened, why it matters, and what to do.
  - **Dismiss**: you've seen it. If it happens again, you'll get a new alert.
  - **This was me**: you caused it yourself, for example by scanning your own
    machine to test it. Alerts like it from that address stop for good.
  - **Show the raw log**: the exact connection records behind the alert.
- **Devices on your network**: everything on your home network this machine
  has seen. Click a name to rename it; unnamed ones are marked New.
- **Connecting in from the internet**: outside addresses that opened
  connections to this machine in the last 7 days, and which ports they used.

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
| Nothing shows up after a reboot | Zeek may not start at boot by itself: `sudo /opt/zeek/bin/zeekctl start`. |
| Other devices at home cannot open the dashboard | Check that `dashboard_access` is `"home-network"` and that you ran `sudo bash install.sh` after changing it. If `ufw` is on, run the installer again and allow port 3000 when it asks. |

---

## What the installer does

For anyone who wants to understand the setup, or do it by hand. Each step
matches a numbered step in `install.sh`.

1. **Checks prerequisites:** Linux with systemd, Python 3, Node.js 20 or
   newer, and Zeek in `/opt/zeek`.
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
   and asks who should be able to open the dashboard (`dashboard_access`).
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
   on: `127.0.0.1` for `this-machine`, `0.0.0.0` for `home-network`. systemd
   starts them at boot and restarts them if they stop. With `home-network`
   and the `ufw` firewall on, it offers to allow port 3000 from home-network
   address ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`).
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
SPEC.md              the build specification
install.sh           installer: checks, builds, and sets up the services
systemd/             the two service definitions install.sh installs
schema.sql           database tables
config.example.json  settings template (copy to config.json)
ingester/
  ingest.py          reads Zeek's logs into the database
tests/
  test_ingest.py     ingester tests: python3 -m unittest discover tests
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
  dashboard on the network (this machine, your home network, or Tailscale).
