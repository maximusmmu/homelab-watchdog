"""Checks the alert rules in detect.py against made-up connections.

Records are built in Zeek's JSON format and stored through ingest.py, the
same path real log lines take. Run with:

    python3 -m unittest discover tests
"""

import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ingester"))
import detect  # noqa: E402
import ingest  # noqa: E402

HOST = "192.168.1.50"
SCANNER = "203.0.113.7"
# An arbitrary moment; detection uses the data's own times, never the clock.
START = 1_700_000_000.0


class DetectTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = ingest.open_database(os.path.join(self.tmp.name, "test.db"))
        self.detector = detect.Detector({HOST})
        self.next_uid = 0

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def connection(self, ts, orig_h, resp_h, resp_p, state="REJ", proto="tcp"):
        self.next_uid += 1
        record = {
            "ts": ts, "uid": f"C{self.next_uid}",
            "id.orig_h": orig_h, "id.orig_p": 40000,
            "id.resp_h": resp_h, "id.resp_p": resp_p,
            "proto": proto, "conn_state": state,
        }
        ingest.insert_connection(self.db, record, {HOST})

    def probe_ports(self, count, start=START, source=SCANNER, resp_h=HOST, first_port=1000, **kwargs):
        """One probe per port, half a second apart, like a scan."""
        for i in range(count):
            self.connection(start + i * 0.5, source, resp_h, first_port + i, **kwargs)

    def alerts(self, kind=None):
        rows = self.db.execute(
            "SELECT kind, severity, title, what_happened, orig_h, evidence_uids, ts FROM alerts"
        ).fetchall()
        return [r for r in rows if kind is None or r[0] == kind]


class PortScanTest(DetectTestCase):
    def test_scan_raises_one_high_alert_with_explanation(self):
        self.probe_ports(20)
        self.assertEqual(self.detector.run(self.db), 1)
        [(kind, severity, title, what_happened, orig_h, evidence, ts)] = self.alerts()
        self.assertEqual((kind, severity, orig_h), ("port_scan", "High", SCANNER))
        self.assertEqual(title, f"Port scan from {SCANNER}")
        self.assertEqual(what_happened, "One host tried 20 different ports on this machine in 10 seconds.")
        self.assertEqual(len(json.loads(evidence)), 20)
        # The alert carries the scan's time, not the time detection ran.
        self.assertAlmostEqual(ts, START + 19 * 0.5)

    def test_unanswered_probes_count_too(self):
        self.probe_ports(20, state="S0")
        self.assertEqual(self.detector.run(self.db), 1)

    def test_fifteen_ports_is_not_a_scan(self):
        self.probe_ports(15)
        self.assertEqual(self.detector.run(self.db), 0)

    def test_ordinary_traffic_is_not_a_scan(self):
        self.probe_ports(30, state="SF")              # completed connections
        self.probe_ports(30, state="S0", proto="udp")  # UDP with no reply is normal
        self.probe_ports(30, resp_h="192.168.1.99")   # aimed at another machine
        self.assertEqual(self.detector.run(self.db), 0)

    def test_ports_spread_over_more_than_five_minutes_are_not_a_scan(self):
        for i in range(20):
            self.connection(START + i * 30, SCANNER, HOST, 1000 + i)  # one every 30 s
        self.assertEqual(self.detector.run(self.db), 0)

    def test_scan_split_across_two_runs_is_caught(self):
        self.probe_ports(10)
        self.assertEqual(self.detector.run(self.db), 0)
        self.probe_ports(10, start=START + 30, first_port=2000)
        self.assertEqual(self.detector.run(self.db), 1)

    def test_no_repeat_alert_within_thirty_minutes(self):
        self.probe_ports(20)
        self.detector.run(self.db)
        # Dismissing it does not invite a second alert for the same scan.
        self.db.execute("UPDATE alerts SET acknowledged = 1")
        self.probe_ports(20, start=START + 10 * 60)
        self.assertEqual(self.detector.run(self.db), 0)
        self.probe_ports(20, start=START + 40 * 60)
        self.assertEqual(self.detector.run(self.db), 1)

    def test_this_was_me_stops_alerts_from_that_source(self):
        self.db.execute(
            "INSERT INTO suppressions (kind, orig_h, created) VALUES ('port_scan', ?, 0)", (SCANNER,)
        )
        self.probe_ports(20)
        self.assertEqual(self.detector.run(self.db), 0)
        # Another source is still watched.
        self.probe_ports(20, source="198.51.100.77")
        self.assertEqual(self.detector.run(self.db), 1)

    def test_scan_from_a_replayed_capture_is_caught(self):
        # A capture from years ago: the data's own times are what count.
        self.probe_ports(20, start=1_500_000_000.0)
        self.assertEqual(self.detector.run(self.db), 1)


class NewDeviceTest(DetectTestCase):
    def setUp(self):
        super().setUp()
        # The first connection ever stored starts the 24-hour learning period.
        self.connection(START, HOST, "93.184.215.14", 443, state="SF")
        self.after_learning = START + detect.LEARNING_SECONDS + 60

    def test_devices_seen_while_learning_raise_no_alert(self):
        self.connection(START + 60, "192.168.1.20", HOST, 22, state="SF")
        self.assertEqual(self.detector.run(self.db), 0)

    def test_new_device_raises_one_medium_alert(self):
        self.connection(self.after_learning, "192.168.1.21", HOST, 22, state="SF")
        self.assertEqual(self.detector.run(self.db), 1)
        [(kind, severity, title, _, orig_h, evidence, _)] = self.alerts()
        self.assertEqual((kind, severity, orig_h), ("new_device", "Medium", "192.168.1.21"))
        self.assertEqual(title, "New device on your network: 192.168.1.21")
        self.assertEqual(len(json.loads(evidence)), 1)
        # Later runs, and later traffic from it, raise nothing more.
        self.connection(self.after_learning + 600, "192.168.1.21", HOST, 22, state="SF")
        self.assertEqual(self.detector.run(self.db), 0)

    def test_named_device_raises_no_alert(self):
        self.connection(self.after_learning, "192.168.1.22", HOST, 22, state="SF")
        self.db.execute("UPDATE devices SET status = 'known' WHERE address = '192.168.1.22'")
        self.assertEqual(self.detector.run(self.db), 0)


class SchemaTest(unittest.TestCase):
    def test_old_database_gains_alert_source_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "old.db")
            old = ingest.sqlite3.connect(path)
            old.execute("CREATE TABLE alerts (id INTEGER PRIMARY KEY, ts REAL, kind TEXT)")
            old.commit()
            old.close()
            db = ingest.open_database(path)
            columns = {row[1] for row in db.execute("PRAGMA table_info(alerts)")}
            db.close()
            self.assertIn("orig_h", columns)


if __name__ == "__main__":
    unittest.main()
