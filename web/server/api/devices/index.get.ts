// GET /api/devices
// The device inventory, most recently seen first, without multicast and
// broadcast group addresses.
export default defineEventHandler(() => {
  return readDb()
    .prepare(`
      SELECT address, mac, hostname, user_label, first_seen, last_seen, status
      FROM devices
      WHERE NOT ${isMulticastOrBroadcastSql('address')}
      ORDER BY last_seen DESC
    `)
    .all()
})
