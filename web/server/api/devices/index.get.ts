// GET /api/devices
// Devices on the local network, most recently seen first. The ingester only
// stores local addresses, but older databases may hold internet addresses
// from before it did, so they are filtered out here as well.
export default defineEventHandler(() => {
  const devices = readDb()
    .prepare(`
      SELECT address, mac, hostname, user_label, first_seen, last_seen, status
      FROM devices
      ORDER BY last_seen DESC
    `)
    .all() as {
    address: string
    mac: string | null
    hostname: string | null
    user_label: string | null
    first_seen: number
    last_seen: number
    status: 'known' | 'unknown'
  }[]

  return devices.filter((device) => isLocalAddress(device.address))
})
