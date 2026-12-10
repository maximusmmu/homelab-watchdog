// Turns away any request that does not come from a local network.
//
// With dashboard_access set to "home-network" the dashboard listens on all of
// this machine's addresses. Normally only devices at home can reach those,
// but if the machine has a public internet address of its own, or the router
// sends all incoming traffic to it, the internet could reach it too. The
// dashboard has no login, so it checks where each request comes from as a
// second line of defence.
//
// With "this-machine", every request comes from 127.0.0.1 and is allowed.
export default defineEventHandler((event) => {
  // `npm run dev` hands requests to the app internally rather than over a
  // real network connection, so there is no visitor address to check. The
  // development server listens on this machine only, so skipping is safe.
  if (import.meta.dev) return

  // The address of the device actually connected. Headers such as
  // X-Forwarded-For are ignored on purpose: a visitor can write anything there.
  const visitor = getRequestIP(event) ?? ''

  if (!isAllowedVisitor(visitor)) {
    throw createError({
      statusCode: 403,
      statusMessage: 'Homelab Watchdog only answers devices on the local network',
    })
  }
})
