// GET /api/summary
// The four counts in the dashboard header, plus the time of the newest
// connection. Device counts cover the local network only (as the device
// list does); the connection count leaves out multicast and broadcast.
export default defineEventHandler(() => {
  const db = readDb()

  // Timestamps in the database are seconds since 1970 (Zeek's format).
  const now = Date.now() / 1000
  const dayAgo = now - 24 * 60 * 60
  // "Today" starts at midnight in the server's own time zone.
  const midnight = new Date()
  midnight.setHours(0, 0, 0, 0)
  const startOfToday = midnight.getTime() / 1000

  // Same filter as /api/devices, so the counts match the list on the page.
  const devices = (
    db.prepare('SELECT address, first_seen FROM devices').all() as {
      address: string
      first_seen: number
    }[]
  ).filter((device) => isLocalAddress(device.address))
  const newToday = devices.filter((device) => device.first_seen >= startOfToday)

  const openAlerts = db
    .prepare('SELECT COUNT(*) AS n FROM alerts WHERE acknowledged = 0')
    .get() as { n: number }

  const connections24h = db
    .prepare(`
      SELECT COUNT(*) AS n FROM connections
      WHERE ts >= ? AND NOT ${isMulticastOrBroadcastSql('resp_h')}
    `)
    .get(dayAgo) as { n: number }

  // Time of the newest connection stored, for the "sensor status" line.
  // Multicast is counted here on purpose: any traffic at all shows that Zeek
  // and the ingester are both still running.
  const latest = db
    .prepare('SELECT MAX(ts) AS ts FROM connections')
    .get() as { ts: number | null }

  return {
    devices_seen: devices.length,
    new_today: newToday.length,
    open_alerts: openAlerts.n,
    connections_24h: connections24h.n,
    latest_connection_ts: latest.ts,
  }
})
