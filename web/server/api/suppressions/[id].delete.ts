// DELETE /api/suppressions/:id
// Undo "this was me": alerts of that kind from that source are raised again
// from now on. Alerts it already cleared stay cleared.
export default defineEventHandler((event) => {
  const id = Number(getRouterParam(event, 'id'))
  if (!Number.isInteger(id) || id < 1) {
    throw createError({ statusCode: 400, statusMessage: 'Suppression id must be a positive whole number' })
  }
  const result = writeDb().prepare('DELETE FROM suppressions WHERE id = ?').run(id)
  if (result.changes === 0) {
    throw createError({ statusCode: 404, statusMessage: `No suppression with id ${id}` })
  }
  return { id, removed: true }
})
