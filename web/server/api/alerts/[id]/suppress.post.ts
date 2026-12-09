// POST /api/alerts/:id/suppress
// "This was me": stop raising this kind of alert for this source address,
// and acknowledge the alert itself.
export default defineEventHandler((event) => {
  const id = alertIdFrom(event)
  const db = writeDb()

  const alert = db.prepare('SELECT * FROM alerts WHERE id = ?').get(id) as AlertRow | undefined
  if (!alert) throw alertNotFound(id)

  // The alerts table has no source address column, so the source is read
  // from the alert's evidence: the address that started the earliest
  // evidence connection. A port scan is one source trying many ports, so
  // every evidence row has the same orig_h.
  const source = db
    .prepare(`
      SELECT orig_h FROM connections
      WHERE uid IN (SELECT value FROM json_each(?))
      ORDER BY ts
      LIMIT 1
    `)
    .get(alert.evidence_uids ?? '[]') as { orig_h: string } | undefined
  if (!source) {
    throw createError({
      statusCode: 409,
      statusMessage: `Alert ${id} has no evidence connections, so there is no source address to suppress`,
    })
  }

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
