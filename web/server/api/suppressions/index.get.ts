// GET /api/suppressions
// Every source the operator marked "this was me", newest first, with the
// device's name if they gave it one.
export default defineEventHandler(() => {
  return readDb()
    .prepare(`
      SELECT s.id, s.kind, s.orig_h, s.created, d.user_label
      FROM suppressions s
      LEFT JOIN devices d ON d.address = s.orig_h
      ORDER BY s.created DESC
    `)
    .all() as {
    id: number
    kind: string
    orig_h: string
    created: number
    user_label: string | null
  }[]
})
