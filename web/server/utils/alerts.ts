// Helpers shared by the /api/alerts routes.
import type { H3Event } from 'h3'

export interface AlertRow {
  id: number
  ts: number
  kind: string
  severity: string
  title: string
  what_happened: string
  why_it_matters: string
  what_to_do: string
  orig_h: string | null // the address the alert is about
  evidence_uids: string | null // JSON array as text
  acknowledged: number // SQLite has no boolean: 0 or 1
}

// Turn a database row into the JSON the dashboard receives: the evidence
// list as a real array and acknowledged as true/false.
export function toAlert(row: AlertRow) {
  return {
    ...row,
    evidence_uids: JSON.parse(row.evidence_uids ?? '[]') as string[],
    acknowledged: row.acknowledged === 1,
  }
}

// Read :id from the URL, rejecting anything that is not a whole number.
export function alertIdFrom(event: H3Event): number {
  const id = Number(getRouterParam(event, 'id'))
  if (!Number.isInteger(id) || id < 1) {
    throw createError({ statusCode: 400, statusMessage: 'Alert id must be a positive whole number' })
  }
  return id
}

export function alertNotFound(id: number) {
  return createError({ statusCode: 404, statusMessage: `No alert with id ${id}` })
}
