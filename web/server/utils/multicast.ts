// Multicast and broadcast addresses are groups, not devices. On a real home
// network most traffic is mDNS and SSDP sent to them (224.0.0.251, ff02::fb,
// 239.255.255.250, 255.255.255.255), which would swamp the device list and
// the connection count. The ingester already keeps them out of `devices`;
// this filter also hides any rows stored before it did.
//
// Returns a SQL condition that is true when `column` holds such an address:
//   IPv4 multicast 224.0.0.0/4  -> first number is 224 to 239
//   IPv6 multicast ff00::/8     -> starts with "ff"
//   broadcast                   -> exactly 255.255.255.255
// The check runs inside SQLite so that counting connections does not mean
// loading every row into JavaScript. `column` is always a fixed column name
// written in our own code, never user input.
export function isMulticastOrBroadcastSql(column: string): string {
  return `(
    ${column} = '255.255.255.255'
    OR (instr(${column}, '.') > 0
        AND CAST(substr(${column}, 1, instr(${column}, '.') - 1) AS INTEGER) BETWEEN 224 AND 239)
    OR (instr(${column}, ':') > 0 AND lower(${column}) LIKE 'ff%')
  )`
}
