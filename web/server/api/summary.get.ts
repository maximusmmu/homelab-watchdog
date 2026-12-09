// GET /api/summary
// The four counts in the dashboard header. Multicast and broadcast
// addresses are left out of both device and connection counts.
export default defineEventHandler(() => {
  const db = readDb()

  // Timestamps in the database are seconds since 1970 (Zeek's format).
  const now = Date.now() / 1000
  const dayAgo = now - 24 * 60 * 60
  // "Today" starts at midnight in the server's own time zone.
  const midnight = new Date()
  midnight.setHours(0, 0, 0, 0)
  const startOfToday = midnight.getTime() / 1000

  const realDevice = `NOT ${isMulticastOrBroadcastSql('address')}`

  const devicesSeen = db
    .prepare(`SELECT COUNT(*) AS n FROM devices WHERE ${realDevice}`)
    .get() as { n: number }

  const newToday = db
    .prepare(`SELECT COUNT(*) AS n FROM devices WHERE ${realDevice} AND first_seen >= ?`)
    .get(startOfToday) as { n: number }

  const openAlerts = db
    .prepare('SELECT COUNT(*) AS n FROM alerts WHERE acknowledged = 0')
    .get() as { n: number }

  const connections24h = db
    .prepare(`
      SELECT COUNT(*) AS n FROM connections
      WHERE ts >= ? AND NOT ${isMulticastOrBroadcastSql('resp_h')}
    `)
    .get(dayAgo) as { n: number }

  return {
    devices_seen: devicesSeen.n,
    new_today: newToday.n,
    open_alerts: openAlerts.n,
    connections_24h: connections24h.n,
  }
})
