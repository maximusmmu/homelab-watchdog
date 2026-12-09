"""Checks that ingest.py stores Zeek's real log format correctly.

The first line of fixtures/conn.log is copied from the live sensor: an mDNS
broadcast, which Zeek logs without duration, orig_bytes or resp_bytes. The
second is a complete TCP connection in the same format. Run with:

    python3 -m unittest discover tests
"""

import json
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ingester"))
import ingest  # noqa: E402

HOST_ADDRESSES = {"192.168.1.50"}


def fixture_lines(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return [line for line in f if line.strip()]


class IngestFixtureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = ingest.open_database(os.path.join(self.tmp.name, "test.db"))
        ingest.ingest_lines(self.db, fixture_lines("conn.log"), ingest.insert_connection, HOST_ADDRESSES)
        ingest.ingest_lines(self.db, fixture_lines("dns.log"), ingest.insert_dns_query)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def row(self, uid):
        self.db.row_factory = sqlite3.Row
        return self.db.execute("SELECT * FROM connections WHERE uid = ?", (uid,)).fetchone()

    def test_incomplete_udp_row_stores_null_for_missing_fields(self):
        row = self.row("CgGWdY3vS9EhfaxBUd")
        self.assertIsNotNone(row)
        self.assertIsNone(row["duration"])
        self.assertIsNone(row["orig_bytes"])
        self.assertIsNone(row["resp_bytes"])
        self.assertEqual(row["conn_state"], "S0")
        self.assertEqual(row["local_orig"], 1)
        self.assertEqual(row["history"], "D")
        self.assertEqual(row["ip_proto"], 17)

    def test_complete_tcp_row(self):
        row = self.row("C4fT9q2LxVb8KdR1Wa")
        self.assertEqual(row["orig_h"], "192.168.1.50")
        self.assertEqual(row["resp_p"], 443)
        self.assertEqual(row["duration"], 0.318114)
        self.assertEqual((row["orig_bytes"], row["resp_bytes"]), (721, 4290))
        self.assertEqual(row["history"], "ShADadFf")
        self.assertEqual(row["ip_proto"], 6)

    def test_new_fields_absent_become_null(self):
        record = json.loads(fixture_lines("conn.log")[1])
        record["uid"] = "Cnofields"
        for key in ("local_orig", "history", "ip_proto"):
            del record[key]
        ingest.insert_connection(self.db, record, HOST_ADDRESSES)
        row = self.row("Cnofields")
        self.assertEqual((row["local_orig"], row["history"], row["ip_proto"]), (None, None, None))

    def test_local_orig_false_stored_as_zero(self):
        record = json.loads(fixture_lines("conn.log")[1])
        record["uid"] = "Cinbound"
        record["local_orig"] = False
        ingest.insert_connection(self.db, record, HOST_ADDRESSES)
        self.assertEqual(self.row("Cinbound")["local_orig"], 0)

    def test_dns_row(self):
        row = self.db.execute("SELECT query, qtype_name, rcode_name, answers FROM dns_queries").fetchone()
        self.assertEqual(row, ("github.com", "A", "NOERROR", '["140.82.112.3"]'))

    def test_devices_skip_host_and_multicast_addresses(self):
        # 192.168.1.50 is the host itself; ff02::fb is the mDNS multicast group.
        addresses = {r[0] for r in self.db.execute("SELECT address FROM devices")}
        self.assertEqual(addresses, {"fe80::da31:34ff:fe5b:72af", "93.184.215.14"})

    def test_multicast_and_broadcast_recognised(self):
        for address in ("224.0.0.251", "239.255.255.250", "ff02::fb", "255.255.255.255"):
            self.assertTrue(ingest.is_multicast_or_broadcast(address), address)
        for address in ("192.168.1.10", "223.255.255.255", "fe80::1", "8.8.8.8"):
            self.assertFalse(ingest.is_multicast_or_broadcast(address), address)


    def test_old_database_gains_new_columns(self):
        path = os.path.join(self.tmp.name, "old.db")
        old = sqlite3.connect(path)
        old.execute("CREATE TABLE connections (uid TEXT PRIMARY KEY, ts REAL, orig_h TEXT, orig_p INTEGER,"
                    " resp_h TEXT, resp_p INTEGER, proto TEXT, service TEXT, duration REAL,"
                    " orig_bytes INTEGER, resp_bytes INTEGER, conn_state TEXT)")
        old.commit()
        old.close()
        db = ingest.open_database(path)
        columns = {r[1] for r in db.execute("PRAGMA table_info(connections)")}
        db.close()
        self.assertTrue({"local_orig", "history", "ip_proto"} <= columns)


class ReplayTest(unittest.TestCase):
    def test_replay_reads_whole_file_and_returns(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "log_dir": os.path.join(HERE, "fixtures"),
                "db_path": os.path.join(tmp, "replay.db"),
                "poll_interval_seconds": 1,
                "host_addresses": HOST_ADDRESSES,
            }
            ingest.run(config, replay=True)  # returns instead of polling forever
            db = sqlite3.connect(config["db_path"])
            counts = [db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                      for t in ("connections", "dns_queries")]
            db.close()
            self.assertEqual(counts, [2, 1])


if __name__ == "__main__":
    unittest.main()
