// Deciding whether an address is on the operator's own network.
//
// Devices on the home network are listed under "On your network" and can be
// named. Anything else is an internet address. The ranges must match
// LOCAL_NETWORKS in ingester/ingest.py, which decides what goes into the
// devices table in the first place.

// IPv4 ranges as [first number, lowest second number, highest second number].
// 172.16.0.0/12, for example, is every address from 172.16.x.x to 172.31.x.x.
const LOCAL_IPV4_RANGES: [number, number, number][] = [
  [10, 0, 255], //    10.0.0.0/8      private (home routers)
  [172, 16, 31], //   172.16.0.0/12   private
  [192, 168, 168], // 192.168.0.0/16  private (most home routers)
  [169, 254, 254], // 169.254.0.0/16  IPv4 link-local
  [100, 64, 127], //  100.64.0.0/10   Tailscale addresses
]

export function isLocalAddress(address: string): boolean {
  if (address.includes(':')) {
    // IPv6: decided by the first group of up to four hex digits. Zeek drops
    // leading zeros, so pad back to four before comparing ("fc0" is 0fc0).
    const firstGroup = address.split(':')[0].toLowerCase().padStart(4, '0')
    return (
      // fe80::/10, IPv6 link-local: fe80 through febf.
      ['fe8', 'fe9', 'fea', 'feb'].some((prefix) => firstGroup.startsWith(prefix)) ||
      // fc00::/7, IPv6 private, including Tailscale's fd7a:… addresses.
      firstGroup.startsWith('fc') ||
      firstGroup.startsWith('fd')
    )
  }

  const [first, second] = address.split('.').map(Number)
  return LOCAL_IPV4_RANGES.some(
    ([rangeFirst, low, high]) => first === rangeFirst && second >= low && second <= high,
  )
}

// Whether the dashboard should answer a visitor from this address: this
// machine itself, or a device on a local network (including Tailscale).
export function isAllowedVisitor(address: string): boolean {
  // An IPv4 visitor can be reported in IPv6 form, e.g. ::ffff:192.168.1.20.
  const plain = address.startsWith('::ffff:') ? address.slice('::ffff:'.length) : address
  const thisMachine = plain === '::1' || plain.startsWith('127.')
  return thisMachine || isLocalAddress(plain)
}
