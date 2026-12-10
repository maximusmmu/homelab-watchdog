"""Looks through stored connections for activity worth an alert.

The ingester calls run_detection() once a minute (and once at the end of a
replay). Two detectors:

  Port scan   one source trying many different ports on this machine
  New device  a device on the home network that has never been seen before

The text of each alert comes from explanations.py.

Time here is always the *data's* time (Zeek's ts), never the clock on the
wall. Zeek logs a connection only once it has ended, and a replayed capture
may be days old, so the wall clock says little about when something happened.
"""

import json

import explanations

# --- Port scan ---------------------------------------------------------------

# More than this many different ports probed by one source...
SCAN_PORT_THRESHOLD = 15
# ...within this many seconds is a port scan.
SCAN_WINDOW_SECONDS = 5 * 60
# One scan keeps producing probes for a while; don't raise a second alert for
# the same source within this long of the first.
SCAN_REPEAT_SECONDS = 30 * 60

# Which connections count as a probe. A scan tries ports one after another,
# and most of them have nothing listening:
#   S0   connection attempted, no reply. What a firewall that silently drops
#        traffic produces.
#   REJ  connection attempted and refused. What a machine with no firewall
#        produces for a closed port. Linux Mint ships with its firewall off,
#        so most probes against it end up here. (The spec counted S0 only,
#        which would miss a scan of a machine with no firewall.)
# A completed connection (SF) is ordinary use, never a probe.
# TCP only: UDP has no handshake, so "no reply" is normal for UDP and
# counting it would raise false alarms.
PROBE_STATES = ("S0", "REJ")

# --- New device --------------------------------------------------------------

# Everything is new when Watchdog first starts, so new-device alerts are held
# back for this long after the first connection ever stored. Otherwise a fresh
# install would begin with an alert for every device in the house.
LEARNING_SECONDS = 24 * 60 * 60
# How many connections to keep as evidence for a new device.
NEW_DEVICE_EVIDENCE = 5


class Detector:
    def __init__(self, host_addresses):
        self.host_addresses = sorted(host_addresses)
        # Connections are only ever added, so SQLite's rowid grows with each
        # insert. Remembering the highest rowid already checked means each run
        # looks only at connections stored since the last one, whatever their
        # timestamps. Starting at 0, the first run checks everything stored,
        # which catches any scan that happened while the ingester was stopped.
        self.last_rowid = 0

    def run(self, db):
        """Check for new alerts and store them. Returns how many were raised."""
        newest_rowid = db.execute("SELECT COALESCE(MAX(rowid), 0) FROM connections").fetchone()[0]
        raised = self.find_port_scans(db, newest_rowid) + find_new_devices(db)
        self.last_rowid = newest_rowid
        db.commit()
        return raised

    def find_port_scans(self, db, newest_rowid):
        hosts = ",".join("?" * len(self.host_addresses))
        probe_filter = f"""
            proto = 'tcp'
            AND conn_state IN ({",".join("?" * len(PROBE_STATES))})
            AND resp_h IN ({hosts})
        """
        probe_args = [*PROBE_STATES, *self.host_addresses]

        # Sources that sent a probe since the last run, and the time of their
        # latest one. That time is where each source's 5-minute window ends.
        sources = db.execute(
            f"""
            SELECT orig_h, MAX(ts) FROM connections
            WHERE rowid > ? AND rowid <= ? AND {probe_filter}
            GROUP BY orig_h
            """,
            [self.last_rowid, newest_rowid, *probe_args],
        ).fetchall()

        raised = 0
        for source, window_end in sources:
            if source in self.host_addresses or is_suppressed(db, "port_scan", source):
                continue
            if alerted_recently(db, source, window_end):
                continue

            probes = db.execute(
                f"""
                SELECT uid, ts, resp_p FROM connections
                WHERE orig_h = ? AND ts BETWEEN ? AND ? AND {probe_filter}
                ORDER BY ts
                """,
                [source, window_end - SCAN_WINDOW_SECONDS, window_end, *probe_args],
            ).fetchall()
            ports = {resp_p for _, _, resp_p in probes}
            if len(ports) <= SCAN_PORT_THRESHOLD:
                continue

            seconds = round(probes[-1][1] - probes[0][1])
            store_alert(
                db,
                explanations.port_scan(source, len(ports), seconds),
                ts=window_end,
                source=source,
                evidence=[uid for uid, _, _ in probes],
            )
            raised += 1
        return raised


def find_new_devices(db):
    first_ever = db.execute("SELECT MIN(ts) FROM connections").fetchone()[0]
    if first_ever is None:
        return 0

    # Unnamed devices first seen after the learning period that have never had
    # a new-device alert. Each address gets one alert, ever: dismissing it
    # does not bring it back.
    devices = db.execute(
        """
        SELECT address, first_seen FROM devices
        WHERE status = 'unknown'
          AND first_seen > ?
          AND address NOT IN (SELECT orig_h FROM alerts WHERE kind = 'new_device')
        """,
        (first_ever + LEARNING_SECONDS,),
    ).fetchall()

    for address, first_seen in devices:
        evidence = db.execute(
            """
            SELECT uid FROM connections
            WHERE orig_h = ? OR resp_h = ?
            ORDER BY ts
            LIMIT ?
            """,
            (address, address, NEW_DEVICE_EVIDENCE),
        ).fetchall()
        store_alert(
            db,
            explanations.new_device(address),
            ts=first_seen,
            source=address,
            evidence=[uid for (uid,) in evidence],
        )
    return len(devices)


def is_suppressed(db, kind, source):
    """The operator said "this was me" about this kind of alert from this source."""
    row = db.execute(
        "SELECT 1 FROM suppressions WHERE kind = ? AND orig_h = ?", (kind, source)
    ).fetchone()
    return row is not None


def alerted_recently(db, source, ts):
    """A port scan alert for this source within 30 minutes of ts, either side.
    Dismissed alerts count too: dismissing an alert is not asking for it again
    a minute later while the same scan is still going."""
    row = db.execute(
        """
        SELECT 1 FROM alerts
        WHERE kind = 'port_scan' AND orig_h = ? AND ABS(ts - ?) < ?
        """,
        (source, ts, SCAN_REPEAT_SECONDS),
    ).fetchone()
    return row is not None


def store_alert(db, text, ts, source, evidence):
    db.execute(
        """
        INSERT INTO alerts
            (ts, kind, severity, title, what_happened, why_it_matters, what_to_do,
             orig_h, evidence_uids)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ts,
            text["kind"],
            text["severity"],
            text["title"],
            text["what_happened"],
            text["why_it_matters"],
            text["what_to_do"],
            source,
            json.dumps(evidence),
        ),
    )
