// GET /api/alerts
// Recent alerts, newest first. Acknowledged alerts are left out unless the
// request says ?all=true.
export default defineEventHandler((event) => {
  const includeAcknowledged = getQuery(event).all === 'true'
  const where = includeAcknowledged ? '' : 'WHERE acknowledged = 0'

  // The feed is meant to stay short (see SPEC §5), so a fixed cap is enough;
  // there is no paging.
  const rows = readDb()
    .prepare(`SELECT * FROM alerts ${where} ORDER BY ts DESC LIMIT 100`)
    .all() as AlertRow[]

  return rows.map(toAlert)
})
