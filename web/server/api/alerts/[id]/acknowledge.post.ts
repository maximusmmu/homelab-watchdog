// POST /api/alerts/:id/acknowledge
// Mark an alert as seen, which removes it from the default feed.
export default defineEventHandler((event) => {
  const id = alertIdFrom(event)

  const result = writeDb().prepare('UPDATE alerts SET acknowledged = 1 WHERE id = ?').run(id)
  if (result.changes === 0) throw alertNotFound(id)

  return { id, acknowledged: true }
})
