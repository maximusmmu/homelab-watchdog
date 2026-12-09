// Turning stored values into words a non-specialist can read.
// Everything in this folder is available to every page and component.

// Zeek timestamps are seconds since 1970; JavaScript dates count milliseconds.
function toDate(ts: number): Date {
  return new Date(ts * 1000)
}

// "Today at 2:04 PM" or "Dec 7 at 2:04 PM".
export function formatTime(ts: number): string {
  const date = toDate(ts)
  const time = date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  if (date.toDateString() === new Date().toDateString()) return `Today at ${time}`
  const day = date.toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })
  return `${day} at ${time}`
}

// "just now", "5 minutes ago", "3 hours ago", "2 days ago".
export function timeAgo(ts: number, now = Date.now() / 1000): string {
  const seconds = Math.round(now - ts)
  if (seconds < 60) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`
  const hours = Math.round(minutes / 60)
  if (hours < 48) return `${hours} hour${hours === 1 ? '' : 's'} ago`
  const days = Math.round(hours / 24)
  return `${days} days ago`
}

// Zeek's conn_state codes, in plain words. Wording follows Zeek's own
// documentation for each code. UDP has no handshake, so for UDP "S0" means a
// message went out with no reply, not a failed connection attempt.
const CONN_STATES: Record<string, string> = {
  S0: 'Tried to connect, no reply',
  S1: 'Connected, still open',
  SF: 'Connected and closed normally',
  REJ: 'Connection refused',
  S2: 'Connected; sender started closing, no answer',
  S3: 'Connected; receiver started closing, no answer',
  RSTO: 'Connected, then cut off by the sender',
  RSTR: 'Connected, then cut off by the receiver',
  RSTOS0: 'Tried to connect, then gave up',
  RSTRH: 'Receiver answered, then cut off',
  SH: 'Tried to connect and hung up, no reply',
  SHR: 'Receiver answered and hung up',
  OTH: 'Only part of the conversation was seen',
}

export function describeConnState(state: string | null, proto: string | null): string {
  if (!state) return 'Unknown'
  if (proto !== 'tcp' && state === 'S0') return 'Sent, no reply'
  if (proto !== 'tcp' && state === 'SF') return 'Sent and answered'
  return CONN_STATES[state] ?? 'Unknown'
}

// Byte counts as "1.2 KB". Zeek leaves them out for connections that never
// carried data, so null shows as a dash.
export function formatBytes(bytes: number | null): string {
  if (bytes === null || bytes === undefined) return '—'
  if (bytes < 1000) return `${bytes} B`
  if (bytes < 1_000_000) return `${(bytes / 1000).toFixed(1)} KB`
  return `${(bytes / 1_000_000).toFixed(1)} MB`
}
