// GET /api/alerts
// Recent alerts, most serious first, and newest first within each severity.
// Acknowledged alerts are left out unless the request says ?all=true.
export default defineEventHandler((event) => {
  const includeAcknowledged = getQuery(event).all === 'true'
  const where = includeAcknowledged ? '' : 'WHERE acknowledged = 0'

  // Severity is stored as text, and alphabetical order (High, Low, Medium)
  // is wrong, so CASE turns it into a rank to sort by. The feed is meant to
  // stay short (see SPEC §5), so a fixed cap is enough; there is no paging.
  const rows = readDb()
    .prepare(`
      SELECT * FROM alerts
      ${where}
      ORDER BY
        CASE severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 WHEN 'Low' THEN 3 ELSE 4 END,
        ts DESC
      LIMIT 100
    `)
    .all() as AlertRow[]

  return rows.map(toAlert)
})
