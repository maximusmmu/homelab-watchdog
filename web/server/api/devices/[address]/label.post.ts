// POST /api/devices/:address/label   body: {"label": "Living room TV"}
// Give a device a name. Naming it also marks it 'known', since the operator
// has now recognised it.
export default defineEventHandler(async (event) => {
  // IPv6 addresses contain colons, so the client may send the address
  // percent-encoded; decode it back to the stored form.
  const address = getRouterParam(event, 'address', { decode: true }) ?? ''

  const body = await readBody(event)
  const label = typeof body?.label === 'string' ? body.label.trim() : ''
  if (label === '' || label.length > 100) {
    throw createError({
      statusCode: 400,
      statusMessage: 'Send JSON like {"label": "Living room TV"}, 1 to 100 characters',
    })
  }

  const db = writeDb()
  const result = db
    .prepare(`UPDATE devices SET user_label = ?, status = 'known' WHERE address = ?`)
    .run(label, address)
  if (result.changes === 0) {
    throw createError({ statusCode: 404, statusMessage: `No device with address ${address}` })
  }
  // Naming the device is what its new-device alert asks for, so that alert
  // is done with.
  db.prepare(`UPDATE alerts SET acknowledged = 1 WHERE kind = 'new_device' AND orig_h = ?`)
    .run(address)

  return { address, user_label: label, status: 'known' }
})
