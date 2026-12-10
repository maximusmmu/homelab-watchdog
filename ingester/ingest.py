"""Homelab Watchdog ingester.

Follows Zeek's JSON conn.log and dns.log as they grow and copies each entry
into SQLite. Runs continuously. install.sh sets it up as a system service;
to run it by hand instead:

    python3 ingester/ingest.py --config config.json

To load a saved capture instead (logs Zeek already wrote, e.g. from
`zeek -r scan.pcap`), read the files once from the start and exit:

    python3 ingester/ingest.py --config config.json --replay --log-dir path/to/logs

Python standard library only, so there is nothing to install beyond Python 3.
"""

import argparse
import ipaddress
import json
import logging
import os
import signal
import sqlite3
import subprocess
import sys
import time

from detect import Detector

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(REPO_ROOT, "schema.sql")
DEFAULT_CONFIG_PATH = os.path.join(REPO_ROOT, "config.json")

# How often to write a one-line progress summary to the log, and to look
# for activity worth an alert (detect.py).
SUMMARY_INTERVAL_SECONDS = 60

log = logging.getLogger("ingest")


def load_config(path):
    """Read settings from a JSON file.

    Settings live in a file rather than in the code because the tool runs on
    two machines (a development laptop and the remote Mint server) whose log
    and database locations differ.
    """
    with open(path, encoding="utf-8") as f:
        config = json.load(f)

    # Resolve a relative database path against the config file's folder, not
    # the current directory, so the result does not depend on where the
    # ingester was started from.
    config_dir = os.path.dirname(os.path.abspath(path))
    config["db_path"] = os.path.join(config_dir, config["db_path"])
    config.setdefault("poll_interval_seconds", 1)
    # This machine's own addresses: found automatically, plus any listed in
    # the config (for example a public address the machine cannot see on its
    # own network cards because a router forwards traffic to it).
    config["host_addresses"] = (
        detect_host_addresses() | {"127.0.0.1", "::1"} | set(config.get("host_addresses", []))
    )
    return config


def detect_host_addresses():
    """Ask Linux for every address on this machine's network cards.

    Saves the operator from looking up and typing the addresses, which also
    change when the router hands out a new one. Runs once at startup, so a
    restart picks up a changed address. `ip -j` prints JSON, so no text
    parsing is needed.
    """
    try:
        output = subprocess.run(
            ["ip", "-j", "addr"], capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        # Not Linux, or no `ip` command: fall back to the config file's list.
        log.warning("could not list this machine's addresses; using host_addresses from config only")
        return set()

    addresses = set()
    for interface in json.loads(output):
        for address_info in interface.get("addr_info", []):
            addresses.add(address_info["local"])
    return addresses


def open_database(db_path):
    db = sqlite3.connect(db_path)
    # WAL mode lets the API read while the ingester writes; in SQLite's
    # default mode a writer blocks every reader.
    db.execute("PRAGMA journal_mode=WAL")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        db.executescript(f.read())

    # These columns were added to the schema after the first version.
    # CREATE TABLE IF NOT EXISTS leaves an existing table unchanged, so a
    # database made by the earlier schema gets them added here instead.
    existing = {row[1] for row in db.execute("PRAGMA table_info(connections)")}
    for name, sql_type in (("local_orig", "INTEGER"), ("history", "TEXT"), ("ip_proto", "INTEGER")):
        if name not in existing:
            db.execute(f"ALTER TABLE connections ADD COLUMN {name} {sql_type}")
    if "orig_h" not in {row[1] for row in db.execute("PRAGMA table_info(alerts)")}:
        db.execute("ALTER TABLE alerts ADD COLUMN orig_h TEXT")
    return db


class LogTailer:
    """Reads lines appended to one Zeek log file, surviving log rotation."""

    def __init__(self, path, start_at_end):
        self.path = path
        self.handle = None
        self.inode = None
        # Bytes after the last newline. Zeek writes in buffered chunks, so a
        # read can end halfway through a line; keep that piece until the rest
        # of the line arrives instead of parsing half a JSON object.
        self.partial = b""
        self._open(start_at_end)

    def _open(self, seek_to_end):
        try:
            self.handle = open(self.path, "rb")
        except FileNotFoundError:
            self.handle = None
            return
        self.inode = os.fstat(self.handle.fileno()).st_ino
        self.partial = b""
        if seek_to_end:
            # Do not backfill history: only traffic from now on is ingested.
            self.handle.seek(0, os.SEEK_END)
        log.info("following %s (inode %s)", self.path, self.inode)

    def _read_complete_lines(self):
        data = self.handle.read()
        if not data:
            return []
        pieces = (self.partial + data).split(b"\n")
        self.partial = pieces.pop()  # incomplete last line, or b"" if none
        return [p.decode("utf-8", errors="replace") for p in pieces if p.strip()]

    def read_new_lines(self):
        if self.handle is None:
            # The file did not exist yet. If it has appeared, everything in
            # it is new, so read it from the beginning.
            self._open(seek_to_end=False)
            if self.handle is None:
                return []

        lines = self._read_complete_lines()

        # Rotation handling. Zeek rotates hourly by moving the current log
        # file away and creating a fresh one at the same path. Our open handle
        # still points at the old file (on Linux a handle follows the file,
        # not the name), so reading it would never see new data. The inode
        # number identifies the file itself: if the path now has a different
        # inode than the file we hold open, a rotation has happened.
        try:
            path_inode = os.stat(self.path).st_ino
        except FileNotFoundError:
            # Between Zeek moving the old file away and writing the first
            # entry of the new one, the path does not exist. Keep the old
            # handle and check again on the next poll.
            return lines

        if path_inode != self.inode:
            # Finish reading the old handle first so the last entries Zeek
            # wrote before rotating are not lost, then switch to the new file.
            lines += self._read_complete_lines()
            if self.partial:
                log.warning("%s: discarding incomplete last line at rotation", self.path)
            self.handle.close()
            log.info("%s rotated", self.path)
            self._open(seek_to_end=False)
            if self.handle is not None:
                lines += self._read_complete_lines()
        elif os.fstat(self.handle.fileno()).st_size < self.handle.tell():
            # Same file but shorter than our position: it was truncated in
            # place rather than replaced. Zeek does not do this, but other
            # tools might; start again from the top rather than reading
            # nothing forever.
            log.info("%s truncated; reading from start", self.path)
            self.handle.seek(0)
            self.partial = b""
            lines += self._read_complete_lines()

        return lines

    def read_remaining_lines(self):
        """For replay: every line to the end of the file, including a last
        line with no newline (a finished file will get no more data)."""
        lines = self.read_new_lines()
        if self.partial.strip():
            lines.append(self.partial.decode("utf-8", errors="replace"))
            self.partial = b""
        return lines

    def close(self):
        if self.handle is not None:
            self.handle.close()


# Address ranges that belong to the operator's own network. Listed out
# rather than using Python's is_private, which also counts some reserved
# internet ranges as private. Must match LOCAL_RANGES in
# web/server/utils/network.ts, which the dashboard uses.
LOCAL_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),      # private (home routers)
    ipaddress.ip_network("172.16.0.0/12"),   # private
    ipaddress.ip_network("192.168.0.0/16"),  # private (most home routers)
    ipaddress.ip_network("169.254.0.0/16"),  # IPv4 link-local
    ipaddress.ip_network("100.64.0.0/10"),   # Tailscale addresses
    ipaddress.ip_network("fe80::/10"),       # IPv6 link-local
    ipaddress.ip_network("fc00::/7"),        # IPv6 private, incl. Tailscale
]


def is_local_address(address):
    # The device inventory covers the operator's own network only. Internet
    # servers this machine talks to are not devices the operator could name:
    # one web page reaches dozens of them and they change constantly, so
    # including them would bury the real devices. Every connection is still
    # stored in `connections`, and the dashboard lists internet addresses
    # that connect in separately. Multicast and broadcast fall outside these
    # ranges too, so they are left out as well.
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in network for network in LOCAL_NETWORKS)


def upsert_device(db, address, ts):
    # A new address starts as 'unknown' until the operator labels it. For an
    # address already present only last_seen moves; MAX() keeps it from going
    # backwards, since Zeek logs a connection when it ends, not in start order.
    db.execute(
        """
        INSERT INTO devices (address, first_seen, last_seen, status)
        VALUES (?, ?, ?, 'unknown')
        ON CONFLICT (address) DO UPDATE SET
            first_seen = MIN(first_seen, excluded.first_seen),
            last_seen  = MAX(last_seen, excluded.last_seen)
        """,
        (address, ts, ts),
    )


def insert_connection(db, record, host_addresses):
    # Zeek's JSON output leaves out fields that have no value: unfinished
    # and connectionless records (a one-packet UDP broadcast, say) have no
    # duration, orig_bytes or resp_bytes. Optional fields therefore use
    # .get() and become NULL instead of stopping the insert.
    local_orig = record.get("local_orig")
    if local_orig is not None:
        # SQLite has no boolean type; store Zeek's true/false as 1/0.
        local_orig = 1 if local_orig else 0

    db.execute(
        """
        INSERT OR IGNORE INTO connections
            (uid, ts, orig_h, orig_p, resp_h, resp_p, proto, service,
             duration, orig_bytes, resp_bytes, conn_state,
             local_orig, history, ip_proto)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record["uid"],
            record["ts"],
            record["id.orig_h"],
            record["id.orig_p"],
            record["id.resp_h"],
            record["id.resp_p"],
            record.get("proto"),
            record.get("service"),
            record.get("duration"),
            record.get("orig_bytes"),
            record.get("resp_bytes"),
            record.get("conn_state"),
            local_orig,
            record.get("history"),
            record.get("ip_proto"),
        ),
    )
    # Record the other end of the connection as a device if it is on the
    # local network. The monitoring machine appears in nearly every
    # connection, so its own addresses (from the config) are skipped.
    for address in (record["id.orig_h"], record["id.resp_h"]):
        if address not in host_addresses and is_local_address(address):
            upsert_device(db, address, record["ts"])


def insert_dns_query(db, record):
    answers = record.get("answers")
    db.execute(
        """
        INSERT OR IGNORE INTO dns_queries
            (uid, ts, query, qtype_name, rcode_name, answers)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            record["uid"],
            record["ts"],
            record.get("query"),
            record.get("qtype_name"),
            record.get("rcode_name"),
            json.dumps(answers) if answers is not None else None,
        ),
    )


def ingest_lines(db, lines, insert, *extra):
    """Parse and insert each line; return how many were handled."""
    count = 0
    for line in lines:
        try:
            record = json.loads(line)
            insert(db, record, *extra)
            count += 1
        except (json.JSONDecodeError, KeyError) as error:
            # One bad line should not stop ingestion of everything after it.
            log.warning("skipping unreadable line (%s): %.200s", error, line)
    return count


def run(config, replay=False):
    db = open_database(config["db_path"])
    log.info("database %s", config["db_path"])

    # Live mode starts at the end of each file: history is not backfilled.
    # Replay mode starts at the beginning, because the whole file is the data.
    start_at_end = not replay
    conn_log = LogTailer(os.path.join(config["log_dir"], "conn.log"), start_at_end)
    dns_log = LogTailer(os.path.join(config["log_dir"], "dns.log"), start_at_end)
    detector = Detector(config["host_addresses"])

    stopping = False

    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True

    # systemd stops a service (and plain `kill` stops a program) by sending
    # SIGTERM. Catch it to shut down cleanly, committing whatever was read.
    signal.signal(signal.SIGTERM, request_stop)

    conn_count = dns_count = 0
    last_summary = time.monotonic()
    try:
        if replay:
            # A saved capture will not grow, so read it once to the end and
            # stop instead of polling.
            conn_count = ingest_lines(
                db, conn_log.read_remaining_lines(), insert_connection, config["host_addresses"]
            )
            dns_count = ingest_lines(db, dns_log.read_remaining_lines(), insert_dns_query)
            db.commit()
            alerts = detector.run(db)
            log.info(
                "replay finished: %d connections, %d DNS queries, %d alerts",
                conn_count, dns_count, alerts,
            )
            return

        while not stopping:
            conn_count += ingest_lines(
                db, conn_log.read_new_lines(), insert_connection, config["host_addresses"]
            )
            dns_count += ingest_lines(db, dns_log.read_new_lines(), insert_dns_query)
            # One commit per poll keeps writes batched; committing per row
            # would be far slower on a laptop disk.
            db.commit()

            if time.monotonic() - last_summary >= SUMMARY_INTERVAL_SECONDS:
                alerts = detector.run(db)
                log.info(
                    "last minute: %d connections, %d DNS queries, %d new alerts",
                    conn_count, dns_count, alerts,
                )
                # A missing log file is waited for rather than treated as an
                # error (Zeek creates it with its first entry), but repeat it
                # every minute so a wrong log_dir cannot go unnoticed.
                for tailer in (conn_log, dns_log):
                    if tailer.handle is None:
                        log.warning(
                            "%s does not exist yet. If Zeek has been running for a while, "
                            "log_dir in the config points at the wrong folder.", tailer.path,
                        )
                conn_count = dns_count = 0
                last_summary = time.monotonic()

            time.sleep(config["poll_interval_seconds"])
    except KeyboardInterrupt:
        pass
    finally:
        db.commit()
        db.close()
        conn_log.close()
        dns_log.close()
        log.info("stopped")


def main():
    parser = argparse.ArgumentParser(description="Copy Zeek logs into SQLite.")
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH, help="path to config JSON")
    parser.add_argument(
        "--replay", action="store_true",
        help="read conn.log and dns.log from the beginning once, then exit",
    )
    parser.add_argument("--log-dir", help="read logs from this folder instead of log_dir in the config")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config = load_config(args.config)
    log.info("this machine's addresses: %s", ", ".join(sorted(config["host_addresses"])))
    if args.log_dir:
        config["log_dir"] = args.log_dir

    # Zeek usually runs as root, so its log directory is often unreadable to
    # an ordinary user. Name the path and the fix rather than show a traceback.
    if not os.path.isdir(config["log_dir"]):
        log.error(
            "log directory %s does not exist or cannot be accessed by this user. "
            "Check log_dir in %s, and that this user can enter every folder on the path.",
            config["log_dir"], args.config,
        )
        sys.exit(1)
    try:
        run(config, replay=args.replay)
    except PermissionError as error:
        log.error(
            "permission denied reading %s. Run the ingester as a user that can "
            "read Zeek's logs (for example, give a group read access to the log "
            "directory and add this user to it), or run it with sudo.",
            error.filename,
        )
        sys.exit(1)
    except sqlite3.OperationalError as error:
        log.error("cannot open or write database %s: %s", config["db_path"], error)
        sys.exit(1)


if __name__ == "__main__":
    main()
