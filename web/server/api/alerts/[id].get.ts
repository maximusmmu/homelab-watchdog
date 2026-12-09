// GET /api/alerts/:id
// One alert, plus the connection rows its evidence_uids point to (what the
// dashboard's "Show the raw log" button displays).
export default defineEventHandler((event) => {
  const id = alertIdFrom(event)
  const db = readDb()

  const alert = db.prepare('SELECT * FROM alerts WHERE id = ?').get(id) as AlertRow | undefined
  if (!alert) throw alertNotFound(id)

  // evidence_uids is stored as a JSON array of text. SQLite's json_each turns
  // that array into rows, so the lookup is a single ordinary IN query.
  const connections = db
    .prepare(`
      SELECT * FROM connections
      WHERE uid IN (SELECT value FROM json_each(?))
      ORDER BY ts
    `)
    .all(alert.evidence_uids ?? '[]')

  return { ...toAlert(alert), connections }
})
