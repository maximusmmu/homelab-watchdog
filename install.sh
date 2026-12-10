#!/usr/bin/env bash
# Homelab Watchdog installer.
#
#   sudo bash install.sh              install, or update after `git pull`
#   sudo bash install.sh --uninstall  stop and remove the services (keeps your data)
#
# Every step says what it is doing and why. Running it again is safe: your
# settings (config.json) and data (watchdog.db) are never overwritten.

# Stop at the first command that fails, instead of carrying on half-installed.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"  # this folder
ZEEK_DIR="${ZEEK_DIR:-/opt/zeek}"                     # where Zeek is installed
SERVICES=(homelab-watchdog-ingest homelab-watchdog-web)

step() { printf '\n==> %s\n' "$1"; }
ok() { printf '    ok: %s\n' "$1"; }
warn() { printf '    WARNING: %s\n' "$1"; }
fail() {
  printf '\n    PROBLEM: %s\n\n' "$1" >&2
  exit 1
}
ask() {
  local answer
  read -r -p "    $1 [y/N] " answer
  [[ $answer =~ ^[Yy] ]]
}

# --- Who is installing --------------------------------------------------------
# Installing services needs root, but the tool itself runs as the person
# installing it. If it ran as root, the database would belong to root.
[[ $EUID -eq 0 ]] || fail "Run this with sudo:  sudo bash install.sh"
RUN_USER="${SUDO_USER:-}"
[[ -n $RUN_USER && $RUN_USER != root ]] ||
  fail "Run this with sudo from your own account, not while logged in as root."

# --- Uninstall ----------------------------------------------------------------
if [[ ${1:-} == --uninstall ]]; then
  step "Stopping and removing the Homelab Watchdog services"
  for service in "${SERVICES[@]}"; do
    systemctl disable --now "$service" 2>/dev/null || true
    rm -f "/etc/systemd/system/$service.service"
  done
  systemctl daemon-reload
  ok "Removed. Your settings and data are still in $DIR."
  exit 0
fi

# --- 1. Prerequisites ---------------------------------------------------------
step "1/7 Checking what is installed"

[[ $(uname -s) == Linux ]] || fail "Homelab Watchdog runs on Linux only (Zeek does not run elsewhere)."
command -v systemctl >/dev/null || fail "This installer needs systemd, which Linux Mint and Ubuntu use."
# systemd splits commands on spaces, so the folder path must not contain any.
[[ $DIR != *" "* ]] || fail "Move this folder somewhere without spaces in its path, then run again."

PYTHON="$(command -v python3)" || fail "Python 3 is missing. Install it with:  sudo apt install python3"
ok "Python: $("$PYTHON" --version)"

# sudo does not see Node installed with nvm, so it can be named with NODE=.
NODE="${NODE:-$(command -v node || true)}"
[[ -n $NODE ]] || fail "Node.js is missing. Install version 20 or newer from https://nodejs.org/en/download
    If you installed it with nvm, run:  sudo NODE=\$(which node) bash install.sh"
node_major="$("$NODE" -p 'process.versions.node.split(".")[0]')"
((node_major >= 20)) || fail "Node.js $("$NODE" --version) is too old; version 20 or newer is needed."
ok "Node.js: $("$NODE" --version)"

[[ -x $ZEEK_DIR/bin/zeek ]] ||
  fail "Zeek was not found in $ZEEK_DIR. Install it first (https://zeek.org), or run with ZEEK_DIR=/its/folder."
ok "Zeek: $("$ZEEK_DIR/bin/zeek" --version)"

# Run a command as the installing user, able to find Node and npm.
USER_PATH="$(dirname "$NODE"):/usr/local/bin:/usr/bin:/bin"
as_user() { sudo -u "$RUN_USER" -H env PATH="$USER_PATH" "$@"; }

# --- 2. Zeek settings ---------------------------------------------------------
step "2/7 Checking Zeek's settings"

LOCAL_ZEEK="$ZEEK_DIR/share/zeek/site/local.zeek"
missing=()
grep -Eq '^\s*redef\s+LogAscii::use_json\s*=\s*T' "$LOCAL_ZEEK" || missing+=('redef LogAscii::use_json = T;')
grep -Eq '^\s*redef\s+ignore_checksums\s*=\s*T' "$LOCAL_ZEEK" || missing+=('redef ignore_checksums = T;')

if ((${#missing[@]})); then
  echo "    Zeek needs these lines in $LOCAL_ZEEK:"
  printf '        %s\n' "${missing[@]}"
  echo "    The first makes Zeek write logs as JSON, which the ingester reads. The second"
  echo "    keeps this machine's own outgoing traffic, which Zeek would otherwise discard"
  echo "    because the network card fills in part of each packet after Zeek sees it."
  ask "Add them and restart Zeek now?" ||
    fail "Add the lines above to $LOCAL_ZEEK, run  sudo $ZEEK_DIR/bin/zeekctl deploy  and run this installer again."
  printf '\n# Added by Homelab Watchdog install.sh\n' >>"$LOCAL_ZEEK"
  printf '%s\n' "${missing[@]}" >>"$LOCAL_ZEEK"
  "$ZEEK_DIR/bin/zeekctl" deploy
fi
ok "Zeek writes JSON logs and ignores checksums"

if "$ZEEK_DIR/bin/zeekctl" status 2>/dev/null | grep -q running; then
  ok "Zeek is running"
else
  warn "Zeek does not seem to be running. Start it with:  sudo $ZEEK_DIR/bin/zeekctl start"
fi

# --- 3. Settings file ---------------------------------------------------------
step "3/7 Settings"

# Read one setting from config.json, or a default if it is not there.
read_setting() {
  "$PYTHON" -c 'import json, sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], sys.argv[3]))' \
    "$DIR/config.json" "$1" "$2"
}

# Ask who may open the dashboard, and save the answer in config.json. Asked
# on first install only; to change it later, edit config.json and run again.
choose_dashboard_access() {
  cat <<'EOF'

    Who should be able to open the dashboard?

      1) Only this machine (recommended to start)
         To view it from your laptop, use Tailscale or an SSH tunnel; both
         check who you are first. Nothing new is opened on your network.

      2) Any device on your home network, at http://<this machine>:3000
         Easiest to use, but the dashboard has no password: anyone on your
         network (family, guests, smart TVs and other gadgets) could see your
         traffic history, and dismiss alerts or mark them "this was me".
         Choose this if you trust everything connected to your network.

    Either way, the dashboard does not answer anyone on the internet.
    You can change this later: dashboard_access in config.json.

EOF
  local choice access=this-machine
  read -r -p "    Choose 1 or 2 [1]: " choice
  if [[ $choice == 2 ]]; then access=home-network; fi
  as_user "$PYTHON" -c '
import json, sys
path, value = sys.argv[1], sys.argv[2]
config = json.load(open(path))
config["dashboard_access"] = value
open(path, "w").write(json.dumps(config, indent=2) + "\n")
' "$DIR/config.json" "$access"
}

if [[ -f $DIR/config.json ]]; then
  ok "Keeping your existing config.json"
else
  as_user cp "$DIR/config.example.json" "$DIR/config.json"
  ok "Created config.json (this machine's own addresses are found automatically)"
  choose_dashboard_access
fi
LOG_DIR="$(read_setting log_dir /opt/zeek/logs/current)"

# The dashboard listens on 127.0.0.1 (this machine only) or 0.0.0.0 (every
# network this machine is on; the dashboard itself still refuses visitors
# from outside a local network).
ACCESS="$(read_setting dashboard_access this-machine)"
case $ACCESS in
  this-machine) HOST=127.0.0.1 ;;
  home-network) HOST=0.0.0.0 ;;
  *) fail "dashboard_access in config.json must be \"this-machine\" or \"home-network\", not \"$ACCESS\"." ;;
esac
ok "Dashboard can be opened from: $ACCESS"

# --- 4. Permission to read Zeek's logs ----------------------------------------
step "4/7 Letting $RUN_USER read Zeek's logs"

# Zeek runs as root, so its logs are normally readable by root only. An ACL
# grants read access to this one account without changing anything else.
command -v setfacl >/dev/null || apt-get install -y acl
# logs/current is usually a link to Zeek's working folder, so follow it to
# the real folder; permissions on the link itself would not apply.
REAL_LOG_DIR="$(readlink -f "$LOG_DIR")"
[[ -d $REAL_LOG_DIR ]] || fail "Zeek's log folder $LOG_DIR does not exist. Is Zeek running? Check log_dir in config.json."
setfacl -R -m "u:$RUN_USER:rX" "$REAL_LOG_DIR"
# A "default" ACL is inherited by files created later, so the fresh log
# files Zeek starts every hour are readable too.
setfacl -d -m "u:$RUN_USER:rX" "$REAL_LOG_DIR"
as_user ls "$LOG_DIR" >/dev/null 2>&1 ||
  fail "$RUN_USER still cannot open $LOG_DIR. A folder above it may be locked down; check with:  namei -l $REAL_LOG_DIR"
ok "$RUN_USER can read $LOG_DIR"

# --- 5. Build the dashboard ---------------------------------------------------
step "5/7 Building the dashboard (this can take a few minutes)"

cd "$DIR/web"
# npm ci installs the exact library versions recorded in package-lock.json.
as_user npm ci --no-audit --no-fund ||
  fail "npm could not install the dashboard's libraries. If the error mentions better-sqlite3,
    run  sudo apt install build-essential python3  and run this installer again."
as_user npm run build
cd "$DIR"
ok "Dashboard built"

# --- 6. Services --------------------------------------------------------------
step "6/7 Installing the services (they start at boot and restart if they stop)"

for service in "${SERVICES[@]}"; do
  # Fill this machine's details into the service file and install it.
  sed -e "s|@USER@|$RUN_USER|g" -e "s|@DIR@|$DIR|g" \
    -e "s|@PYTHON@|$PYTHON|g" -e "s|@NODE@|$NODE|g" -e "s|@HOST@|$HOST|g" \
    "$DIR/systemd/$service.service" >"/etc/systemd/system/$service.service"
done
systemctl daemon-reload
systemctl enable --quiet "${SERVICES[@]}"
# restart rather than start, so running this again after `git pull` loads the new code.
systemctl restart "${SERVICES[@]}"
ok "Services installed and started"

# If the firewall is on, home devices cannot reach the dashboard until it
# allows them. Open port 3000 to home-network address ranges only.
if [[ $ACCESS == home-network ]] && command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  echo "    Your firewall (ufw) is on, so other devices cannot reach the dashboard yet."
  if ask "Allow devices on your home network (and nowhere else) to reach it?"; then
    for range in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16; do
      ufw allow from "$range" to any port 3000 proto tcp comment "Homelab Watchdog dashboard" >/dev/null
    done
    ok "Firewall allows port 3000 from home-network addresses only"
  else
    warn "Other devices cannot open the dashboard until ufw allows port 3000."
  fi
fi

# --- 7. Check ------------------------------------------------------------------
step "7/7 Checking that it works"

dashboard_answers() {
  "$PYTHON" -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:3000/api/summary", timeout=2)' 2>/dev/null
}
for _ in $(seq 30); do
  dashboard_answers && break
  sleep 1
done
systemctl is-active --quiet homelab-watchdog-ingest ||
  fail "The ingester is not running. See why with:  journalctl -u homelab-watchdog-ingest -n 30"
dashboard_answers ||
  fail "The dashboard is not answering. See why with:  journalctl -u homelab-watchdog-web -n 30"
ok "Ingester running, dashboard answering on this machine (port 3000)"

# --- Done ---------------------------------------------------------------------
echo
echo "Homelab Watchdog is installed and running."

# Optional either way: Tailscale shares the dashboard with your own devices
# wherever they are, and with nobody else.
if command -v tailscale >/dev/null; then
  echo
  echo "    Optional: Tailscale can also share the dashboard with your own devices,"
  echo "    including when you are away from home, and with nobody else."
  if ask "Share it over Tailscale now?"; then
    tailscale serve --bg 3000 || warn "Tailscale could not share it; see the message above."
  fi
fi

echo
echo "Open the dashboard:"
if [[ $ACCESS == home-network ]]; then
  # The address this machine uses on the home network: the one its traffic
  # to the internet leaves from.
  LAN_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | grep -oP 'src \K\S+' || true)"
  [[ -n $LAN_IP ]] || LAN_IP="<this machine's address>"
  echo "  From any device at home:  http://$LAN_IP:3000"
fi
cat <<EOF
  On this machine:  http://localhost:3000
  Over Tailscale:   the https:// address Tailscale printed (set up later with:  sudo tailscale serve --bg 3000)
  Over SSH:         on your laptop run  ssh -N -L 3000:localhost:3000 $RUN_USER@$(hostname)
                    then open  http://localhost:3000

Useful commands:
  Is it running?   systemctl status homelab-watchdog-ingest homelab-watchdog-web
  Ingester log:    journalctl -u homelab-watchdog-ingest -f
  Update:          git pull && sudo bash install.sh
  Who can open it: edit dashboard_access in config.json, then  sudo bash install.sh
  Remove:          sudo bash install.sh --uninstall
EOF
