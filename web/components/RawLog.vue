<script setup lang="ts">
// The evidence behind an alert: the connection records Zeek logged. Shown
// as a readable table first, with the exact log fields one more click away
// for anyone who wants to look them up.
const props = defineProps<{ alertId: number }>()

const { data, error } = await useFetch(`/api/alerts/${props.alertId}`)

// Write an address and port the way they are usually written together.
// IPv6 addresses contain colons, so they go in brackets: [fe80::1]:5353.
function endpoint(address: string, port: number): string {
  return address.includes(':') ? `[${address}]:${port}` : `${address}:${port}`
}
</script>

<template>
  <section class="raw-log">
    <p v-if="error" class="error-banner">Could not load the log: {{ error.message }}</p>
    <template v-else-if="data">
      <p class="intro">
        These are the {{ data.connections.length }} connection records from Zeek's log that
        set off this alert. Each row is one attempt to talk to a port on a machine.
      </p>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>From</th>
              <th>To</th>
              <th>Protocol</th>
              <th>Result</th>
              <th>Sent / received</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in data.connections" :key="c.uid">
              <td>{{ formatTime(c.ts) }}</td>
              <td><code>{{ endpoint(c.orig_h, c.orig_p) }}</code></td>
              <td><code>{{ endpoint(c.resp_h, c.resp_p) }}</code></td>
              <td>{{ c.proto }}{{ c.service ? ` (${c.service})` : '' }}</td>
              <td>
                {{ describeConnState(c.conn_state, c.proto) }}
                <span class="meta">{{ c.conn_state }}</span>
              </td>
              <td>{{ formatBytes(c.orig_bytes) }} / {{ formatBytes(c.resp_bytes) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <details>
        <summary>Exact log fields</summary>
        <p class="meta">
          The records as stored, field for field. Zeek documents every field and
          result code in its
          <a
            href="https://docs.zeek.org/en/master/scripts/base/protocols/conn/main.zeek.html"
            target="_blank"
            rel="noopener"
          >connection log reference</a>.
        </p>
        <pre>{{ JSON.stringify(data.connections, null, 2) }}</pre>
      </details>
    </template>
  </section>
</template>

<style scoped>
.raw-log {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #ddd;
}

.intro {
  margin-top: 0;
  color: #555;
}

/* Wide tables scroll sideways on a phone instead of breaking the layout. */
.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}

th,
td {
  padding: 6px 8px;
  border-bottom: 1px solid #e3e3e3;
  text-align: left;
  vertical-align: top;
}

th {
  font-weight: 600;
  color: #555;
}

details {
  margin-top: 12px;
}

summary {
  cursor: pointer;
  color: #1f5fa8;
}

pre {
  max-height: 320px;
  overflow: auto;
  padding: 12px;
  background: #f3f3f3;
  font-size: 0.8rem;
}
</style>
