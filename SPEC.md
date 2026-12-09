# Homelab Watchdog — Implementation Spec

Senior capstone project, Covenant College, Fall 2026.
Author: Maximus Mueller. Advisor: Dr. Humphries.

This document is the build spec for an implementing agent. Work through it in
four passes, in order, verifying each before starting the next. Do not skip
ahead and do not build anything not described here — scope discipline matters
more than features.

---

## 0. Academic context (read this first — it constrains the code)

This software accompanies a ~10-page documentation paper. The paper must
demonstrate mastery of computer science concepts, and the student must be able
to explain every architectural decision verbally, including in a 20-minute
presentation to a non-departmental audience.

Consequences for how you write this code:

- **Favor obvious over clever.** A readable SQL query beats a sophisticated
  one. No metaprogramming, no dynamic imports, no abstractions introduced
  "for later."
- **Comment the *why*, not the *what*.** Where a decision has a reason
  (rotation handling, checksum behavior, threshold choice), say so in a short
  comment. These comments feed the Design & Implementation section.
- **No dependencies beyond what is listed.** Every library added is one the
  student must be prepared to justify.
- **Keep files small and named for their job.** The paper's appendix will
  include code listings.

---

## 1. What this is

A host-based network monitoring tool for homelab operators — people who run
services (game servers, media servers, web apps) on a Linux machine at home and
have no visibility into who is connecting to them.

The origin problem: the author ran a public Minecraft server and was hit with a
DDoS by a banned player. He had no way to tell an attack from an outage, no
record of what had happened, and no idea what to do. Commercial and open-source
monitoring tools (Security Onion, Wazuh, raw Zeek) assume a professional
security analyst. This tool assumes a competent Linux user who is not a
security specialist.

**The contribution is the explanation layer.** Any tool can surface a Zeek
alert. This one answers three questions in plain language for every alert:
what happened, why it matters, what to do about it. If something must be cut
for time, this is the last thing to go.

### Scope

In scope:
- Host-level monitoring: traffic to and from the machine running the tool
- Port scan detection
- Device inventory from passive broadcast discovery
- A web dashboard presenting alerts with plain-language explanations

Out of scope (state these as deliberate boundaries, do not build them):
- Inline or whole-network monitoring (requires physical re-cabling; documented
  as future work)
- Any prevention or blocking — this tool detects and explains, it does not act
- Encrypted payload inspection; this works on connection metadata only
- User accounts, login, sessions (see §2, Authentication)
- Multi-host or multi-site deployment

---

## 2. Architecture

```
Zeek (JSON logs)  →  Python ingester  →  SQLite  →  Nuxt server routes  →  Nuxt UI
     (sensor)          (tail + parse)     (store)        (API)             (browser)
```

Four components, one machine. Deliberately boring.

### Platform

Linux only. Zeek has no practical Windows support, and the target user runs
services on Linux. The dashboard is a web app, so it can be *viewed* from any
platform. State this split plainly; it is a scoping decision, not a gap.

### Zeek

Already installed and running on the target machine (Zeek 8.0, Linux Mint).
Assume logs are at `/opt/zeek/logs/current/` in **JSON format** (one object per
line), configured via `redef LogAscii::use_json = T;` in
`/opt/zeek/share/zeek/site/local.zeek`.

Also assume `redef ignore_checksums = T;` is set. This is required because NIC
checksum offloading causes outbound packets to carry placeholder checksums that
Zeek would otherwise discard — standard practice for host-based capture.

Zeek rotates logs hourly into dated directories. **The ingester must handle
this.** See §3.

Do not write Zeek scripts. Detection logic lives in SQL, not in Zeek.

### Storage: SQLite

SQLite, not MongoDB or Postgres. Reasons, which belong in code comments:
- Zeek log data is rigidly tabular; the schema never varies
- All queries are time-range plus filter — relational work
- No daemon to run or secure on an old laptop also running game servers
- The whole database is one file, so it can be copied over Tailscale and
  inspected locally — which matters when the deployment machine is two hours
  away and SSH-only

Enable WAL mode so the ingester can write while the API reads.

### Authentication: none

The service binds to localhost and is reached over Tailscale, which handles
identity at the network layer. Do not build login, sessions, users, or tokens.
This is a single-user tool. Delegating authentication to the network layer is
a defensible design decision and is documented as such in the paper.

### Polling, not push

The dashboard polls the API every 5 seconds. No WebSockets, no SSE. Zeek's own
log rotation means the data is not truly real-time anyway.

---

## 3. Pass 1 — Schema and ingester

### Stack

Python 3 standard library plus nothing, if possible. `sqlite3` and `json` are
built in. If a dependency is genuinely needed, note why.

### Schema

Create `schema.sql`. Tables:

**`connections`** — one row per Zeek `conn.log` entry
- `uid` TEXT PRIMARY KEY (Zeek's connection UID)
- `ts` REAL (Unix timestamp)
- `orig_h` TEXT, `orig_p` INTEGER (source address and port)
- `resp_h` TEXT, `resp_p` INTEGER (destination address and port)
- `proto` TEXT, `service` TEXT
- `duration` REAL, `orig_bytes` INTEGER, `resp_bytes` INTEGER
- `conn_state` TEXT

**`dns_queries`** — one row per `dns.log` entry
- `uid` TEXT, `ts` REAL, `query` TEXT, `qtype_name` TEXT, `rcode_name` TEXT,
  `answers` TEXT

**`devices`** — one row per observed host
- `address` TEXT PRIMARY KEY, `mac` TEXT, `hostname` TEXT
- `user_label` TEXT (name assigned by the operator)
- `first_seen` REAL, `last_seen` REAL
- `status` TEXT ('known' | 'unknown')

**`alerts`**
- `id` INTEGER PRIMARY KEY, `ts` REAL, `kind` TEXT, `severity` TEXT
- `title` TEXT
- `what_happened` TEXT, `why_it_matters` TEXT, `what_to_do` TEXT
- `evidence_uids` TEXT (JSON array of connection UIDs)
- `acknowledged` INTEGER DEFAULT 0

**`suppressions`** — operator saying "this was me"
- `id` INTEGER PRIMARY KEY, `kind` TEXT, `orig_h` TEXT, `created` REAL

Indexes on `connections(ts)`, `connections(orig_h)`, `dns_queries(ts)`,
`alerts(ts)`.

### Ingester

`ingest.py`. A long-running process that:

1. Opens `/opt/zeek/logs/current/conn.log` and `dns.log`
2. Seeks to the end on first start (do not backfill history)
3. Reads new lines as they appear, `json.loads` each one
4. Inserts into the matching table, ignoring duplicates on `uid`
5. **Handles rotation**: Zeek rotates hourly, replacing the file. Detect this
   by comparing the inode (`os.fstat().st_ino`) to the one held open; when it
   changes, finish reading the old handle, then reopen the path. Comment this
   clearly — it is a real implementation detail worth describing in the paper.
6. Updates `devices` on each connection: upsert the remote address, set
   `first_seen` if new, always update `last_seen`

Config (log directory, database path) goes in a small `config.py` or a JSON
file — **not hardcoded**, because the tool runs on two different machines (a
dorm development laptop and a remote Mint server).

Run it with `nohup` for now. A systemd unit is nice-to-have, not required.

**Verify before pass 2:** run the ingester, generate traffic
(`curl https://example.com`, `dig github.com`), confirm rows appear in both
tables, confirm it survives an hourly rotation.

---

## 4. Pass 2 — API

Nuxt 3 (the student already works in Nuxt 3 and has deployed it behind an
Apache reverse proxy on another project — do not introduce a different
framework unless deemed absolutely superior). Use Nuxt **server routes**; do not build a separate backend
service.

Endpoints, all reading SQLite directly:

- `GET /api/alerts` — recent alerts, newest first, excluding acknowledged ones
  by default; `?all=true` includes them
- `GET /api/alerts/:id` — one alert plus the connection rows its
  `evidence_uids` point to
- `POST /api/alerts/:id/acknowledge` — mark acknowledged
- `POST /api/alerts/:id/suppress` — "this was me": insert a suppression row
  matching `kind` + `orig_h`, and acknowledge the alert
- `GET /api/devices` — device inventory
- `POST /api/devices/:address/label` — set `user_label`, set status to 'known'
- `GET /api/summary` — counts for the dashboard header: devices seen, new
  today, open alerts, connections in the last 24h

Open SQLite read-only from the API where possible. Round any computed numbers
before returning them.

**Verify before pass 3:** each endpoint returns correct JSON against the data
the ingester has collected.

---

## 5. Pass 3 — Dashboard

A single page. Plain, legible, unstyled beyond what is needed to read it.
Polling every 5 seconds.

Layout, top to bottom:

1. **Header** — tool name, sensor status (last ingest time), one line
2. **Summary row** — four metric cards: devices seen, new today, open alerts,
   connections
3. **Alert feed** — the main element. Each alert is a card showing:
   - severity badge (High / Medium / Low) and title
   - timestamp
   - three labeled lines: what happened / why it matters / what to do
   - two buttons: "This was me" (suppress) and "Show the raw log" (expands to
     the underlying connection rows)
4. **Devices** — a bordered list, one row per device: name or address,
   address, first-seen, and a "New" badge for unknown devices. Clicking a name
   lets the operator label it.

Design notes:
- The three explanation lines are the point of the project. They get visual
  priority over timestamps and addresses.
- Do **not** add a severity filter or a search box over the alert feed. If the
  feed needs filtering, the detection tuning has failed. Keeping it short is a
  deliberate design commitment.
- No dark/light theme toggle, no animations, no icons beyond what aids
  scanning.

---

## 6. Pass 4 — Detection and explanation

### Port scan detection

A scheduled query (run every 60 seconds from the ingester process, or a small
separate script). Logic:

> Group `connections` by `orig_h` over a rolling 5-minute window. Count
> distinct `resp_p` where `conn_state` = 'S0' (connection attempted, no
> response). If the count exceeds a threshold (start at 15), raise an alert.

Skip any `orig_h` with a matching row in `suppressions`. Do not raise a
duplicate alert for the same `orig_h` within 30 minutes.

`conn_state = 'S0'` is the key signal: a successful connection is 'SF', a
refused one is 'REJ', and a scan produces a column of 'S0' across many ports.
Comment this.

### Explanation generation

Template-based per alert kind. A port scan alert produces:

- **title**: `Port scan from {orig_h}`
- **severity**: High
- **what_happened**: `One host tried {n} different ports on this machine in
  {duration} seconds.`
- **why_it_matters**: `That is how an attacker maps a machine before picking a
  target — they are looking for a service to attack.`
- **what_to_do**: `Check whether you started this scan yourself. If not, and
  this address is unfamiliar, consider blocking it at your firewall.`

Store `evidence_uids` as the JSON array of UIDs that triggered it.

Write the templates in a single `explanations.py` so they are easy to find,
read, and quote in the paper.

### New device detection

When `devices` gains a row with `status = 'unknown'`, raise a Medium alert with
the same three-field structure. Keep it simple — first seen, no name, suggest
labeling it.

---

## 7. Deliberately deferred (do not build)

These are documented in the paper as future work. Leave hooks where natural,
but write no code:

- DNS anomaly detection
- PCAP replay testing harness
- Inline / whole-network deployment
- Windows support (would require replacing Zeek with an Npcap-based capture
  layer; schema, detection, and UI would be unchanged — this is the argument
  for the layered architecture)
- Any ML-based anomaly detection

---

## 8. Repository layout

```
homelab-watchdog/
  README.md           setup and run instructions
  schema.sql
  config.example.json
  ingester/
    ingest.py
    detect.py
    explanations.py
  web/                Nuxt 3 app
    server/api/
    pages/index.vue
  docs/
    architecture.md   short, with a diagram description for the paper appendix
```

Include a README that an outside reader could follow: prerequisites (Zeek
configured for JSON output, Python 3), setup steps, how to run each component.
The README is part of the documentation the grade considers.

---

## 9. Definition of done

- Ingester runs continuously and survives an hourly Zeek log rotation
- A port scan against the host produces an alert with all three explanation
  fields populated, visible in the dashboard within 60 seconds
- "This was me" suppresses future alerts from that source
- Device list populates and labels persist
- README is accurate enough that a stranger could run it
- Every non-obvious decision carries a one-line comment explaining why
