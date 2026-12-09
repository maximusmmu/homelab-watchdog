// GET /api/inbound
// Internet addresses that opened connections to this machine in the last
// 7 days: players joining a game server, someone probing it, and so on.
// For a homelab this answers "who out there has been connecting to me?",
// which the local device list cannot.
//
// The address that opens a connection is Zeek's orig_h, so grouping by
// orig_h gives one row per outside visitor.
const DAYS = 7

export default defineEventHandler(() => {
  const since = Date.now() / 1000 - DAYS * 24 * 60 * 60

  const rows = readDb()
    .prepare(`
      SELECT orig_h AS address,
             COUNT(*) AS connections,
             GROUP_CONCAT(DISTINCT resp_p) AS ports,
             MIN(ts) AS first_seen,
             MAX(ts) AS last_seen
      FROM connections
      WHERE ts >= ?
      GROUP BY orig_h
      ORDER BY last_seen DESC
    `)
    .all(since) as {
    address: string
    connections: number
    ports: string | null
    first_seen: number
    last_seen: number
  }[]

  // Keep only outside addresses. Local devices are already in the device
  // list, and this machine's own outgoing connections start from a local
  // address, so they drop out here too.
  return rows
    .filter((row) => !isLocalAddress(row.address))
    .slice(0, 100) // a cap, not paging: a long list here is a signal in itself
    .map((row) => ({
      ...row,
      // GROUP_CONCAT returns "443,22,80"; turn it into sorted numbers.
      ports: (row.ports ?? '').split(',').filter(Boolean).map(Number).sort((a, b) => a - b),
    }))
})
