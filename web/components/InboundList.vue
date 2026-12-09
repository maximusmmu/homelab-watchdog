<script setup lang="ts">
// Internet addresses that connected in: one bordered row each, saying how
// often they connected and to which ports. Read-only; these are not devices
// the operator owns, so there is nothing to name.
defineProps<{
  visitors: {
    address: string
    connections: number
    ports: number[]
    last_seen: number
  }[]
}>()

// Show a few ports by number and summarise the rest, so a host that tried
// hundreds of ports does not produce a wall of numbers.
const PORTS_SHOWN = 5

function describePorts(ports: number[]): string {
  if (ports.length === 0) return ''
  const word = ports.length === 1 ? 'port' : 'ports'
  const listed = ports.slice(0, PORTS_SHOWN).join(', ')
  const more = ports.length - PORTS_SHOWN
  return more > 0 ? `${word} ${listed} and ${more} more` : `${word} ${listed}`
}
</script>

<template>
  <p v-if="visitors.length === 0" class="empty">
    No connections from the internet in the last 7 days.
  </p>
  <ul v-else class="visitors">
    <li v-for="visitor in visitors" :key="visitor.address">
      <span class="address">{{ visitor.address }}</span>
      <span>
        {{ visitor.connections.toLocaleString() }}
        connection{{ visitor.connections === 1 ? '' : 's' }}
        <template v-if="visitor.ports.length">to {{ describePorts(visitor.ports) }}</template>
      </span>
      <span class="meta">last seen {{ formatTime(visitor.last_seen) }}</span>
    </li>
  </ul>
</template>

<style scoped>
.visitors {
  list-style: none;
  margin: 0;
  padding: 0;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: #fff;
}

li {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 12px;
  padding: 10px 16px;
  border-bottom: 1px solid #e3e3e3;
}

li:last-child {
  border-bottom: none;
}

.address {
  font-family: ui-monospace, Consolas, monospace;
  font-weight: 600;
}

.empty {
  padding: 16px;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: #fff;
}
</style>
