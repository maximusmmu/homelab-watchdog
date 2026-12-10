-- Homelab Watchdog database schema.
--
-- Why SQLite rather than MongoDB or Postgres:
--   * Zeek log data is rigidly tabular; the columns never vary.
--   * Every query is "time range plus filter", which is relational work.
--   * There is no database daemon to run or secure on an old laptop that is
--     also running game servers.
--   * The whole database is one file, so it can be copied over Tailscale and
--     inspected locally when the deployment machine is far away and SSH-only.
--
-- Every statement uses IF NOT EXISTS so the ingester can apply this file on
-- every start without harming an existing database.

-- One row per Zeek conn.log entry.
CREATE TABLE IF NOT EXISTS connections (
    uid         TEXT PRIMARY KEY,  -- Zeek's connection UID; unique per connection
    ts          REAL,              -- Unix timestamp of the connection's first packet
    orig_h      TEXT,              -- source address
    orig_p      INTEGER,           -- source port
    resp_h      TEXT,              -- destination address
    resp_p      INTEGER,           -- destination port
    proto       TEXT,
    service     TEXT,
    duration    REAL,
    orig_bytes  INTEGER,
    resp_bytes  INTEGER,
    conn_state  TEXT,
    -- Zeek's local_orig boolean stored as 1/0: whether the source address
    -- is on a local network. Separates inbound from outbound traffic
    -- without parsing addresses. NULL when Zeek did not log it.
    local_orig  INTEGER,
    history     TEXT,              -- Zeek's letter codes for connection events, e.g. 'ShADadFf'
    ip_proto    INTEGER            -- IP protocol number (6 = TCP, 17 = UDP)
);

-- One row per Zeek dns.log entry.
-- uid is NOT unique here: several DNS queries can travel over the same UDP
-- flow and so share one connection UID. Duplicates are instead detected on
-- the combination below, which identifies a single logged query.
CREATE TABLE IF NOT EXISTS dns_queries (
    uid         TEXT,
    ts          REAL,
    query       TEXT,
    qtype_name  TEXT,
    rcode_name  TEXT,
    answers     TEXT,              -- JSON array, stored as text
    UNIQUE (uid, ts, query, qtype_name)
);

-- One row per observed host.
CREATE TABLE IF NOT EXISTS devices (
    address     TEXT PRIMARY KEY,
    mac         TEXT,
    hostname    TEXT,
    user_label  TEXT,              -- name assigned by the operator
    first_seen  REAL,
    last_seen   REAL,
    status      TEXT               -- 'known' | 'unknown'
);

CREATE TABLE IF NOT EXISTS alerts (
    id              INTEGER PRIMARY KEY,
    ts              REAL,
    kind            TEXT,
    severity        TEXT,
    title           TEXT,
    what_happened   TEXT,
    why_it_matters  TEXT,
    what_to_do      TEXT,
    orig_h          TEXT,          -- the address the alert is about
    evidence_uids   TEXT,          -- JSON array of connection UIDs
    acknowledged    INTEGER DEFAULT 0
);

-- The operator saying "this was me": future alerts of this kind from this
-- source address are not raised.
CREATE TABLE IF NOT EXISTS suppressions (
    id       INTEGER PRIMARY KEY,
    kind     TEXT,
    orig_h   TEXT,
    created  REAL
);

-- Every dashboard and detection query filters on time, and port scan
-- detection groups by source address, so these columns are indexed.
CREATE INDEX IF NOT EXISTS idx_connections_ts     ON connections (ts);
CREATE INDEX IF NOT EXISTS idx_connections_orig_h ON connections (orig_h);
CREATE INDEX IF NOT EXISTS idx_dns_queries_ts     ON dns_queries (ts);
CREATE INDEX IF NOT EXISTS idx_alerts_ts          ON alerts (ts);
