// POST /api/alerts/:id/suppress
// "This was me": stop raising this kind of alert for this source address,
// and acknowledge the alert itself.
export default defineEventHandler((event) => {
  const id = alertIdFrom(event)
  const db = writeDb()

  const alert = db.prepare('SELECT * FROM alerts WHERE id = ?').get(id) as AlertRow | undefined
  if (!alert) throw alertNotFound(id)

  // Only a port scan has a source that "this was me" makes sense for. A new
  // device alert is resolved by naming the device instead.
  if (alert.kind !== 'port_scan' || !alert.orig_h) {
    throw createError({
      statusCode: 409,
      statusMessage: `Alert ${id} is not a port scan, so there is nothing to stop alerting about`,
    })
  }
  const source = { orig_h: alert.orig_h }

  // Both changes happen together or not at all.
  db.transaction(() => {
    const existing = db
      .prepare('SELECT id FROM suppressions WHERE kind = ? AND orig_h = ?')
      .get(alert.kind, source.orig_h)
    if (!existing) {
      // Seconds since 1970, the same unit as Zeek's ts.
      const created = Date.now() / 1000
      db.prepare('INSERT INTO suppressions (kind, orig_h, created) VALUES (?, ?, ?)')
        .run(alert.kind, source.orig_h, created)
    }
    db.prepare('UPDATE alerts SET acknowledged = 1 WHERE id = ?').run(id)
  })()

  return { id, acknowledged: true, suppressed: { kind: alert.kind, orig_h: source.orig_h } }
})
