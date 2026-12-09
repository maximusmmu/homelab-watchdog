// Database access shared by every API route.
//
// The API reads the same SQLite file that the Python ingester writes, and
// takes its location from the same config.json, so the two halves cannot end
// up pointing at different databases.
//
// better-sqlite3 is the one added dependency: Node has no stable built-in
// SQLite driver, and this one is synchronous, which keeps each route a plain
// top-to-bottom sequence of queries with no callbacks or awaits.
import Database from 'better-sqlite3'
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'

function databasePath(): string {
  // By default config.json sits in the repository root, one folder above
  // web/ where Nuxt is started. WATCHDOG_CONFIG points somewhere else.
  const configPath = resolve(process.env.WATCHDOG_CONFIG ?? '../config.json')
  const config = JSON.parse(readFileSync(configPath, 'utf-8'))
  // Same rule as the ingester: a relative db_path is relative to config.json.
  return resolve(dirname(configPath), config.db_path)
}

function open(options: Database.Options): Database.Database {
  const path = databasePath()
  try {
    return new Database(path, options)
  } catch (error) {
    throw createError({
      statusCode: 503,
      statusMessage: `Cannot open database ${path}. Has the ingester been run? (${error})`,
    })
  }
}

let reader: Database.Database | undefined
let writer: Database.Database | undefined

// Connection for routes that only read. Opening it read-only means SQLite
// itself refuses any write, so a mistake in a read route cannot change data.
export function readDb(): Database.Database {
  reader ??= open({ readonly: true, fileMustExist: true })
  return reader
}

// Connection for the three routes that change data: acknowledge, suppress
// and label. The ingester commits once a second; if a write arrives during
// that commit, wait up to 5 seconds for it rather than failing at once.
export function writeDb(): Database.Database {
  writer ??= open({ fileMustExist: true, timeout: 5000 })
  return writer
}
