<script setup lang="ts">
// The row of four numbers under the header.
defineProps<{
  summary: {
    devices_seen: number
    new_today: number
    open_alerts: number
    connections_24h: number
  }
}>()
</script>

<template>
  <section class="cards">
    <div class="card">
      <div class="number">{{ summary.devices_seen.toLocaleString() }}</div>
      <div class="label">Devices seen</div>
    </div>
    <div class="card">
      <div class="number">{{ summary.new_today.toLocaleString() }}</div>
      <div class="label">New today</div>
    </div>
    <div class="card" :class="{ attention: summary.open_alerts > 0 }">
      <div class="number">{{ summary.open_alerts.toLocaleString() }}</div>
      <div class="label">Open alerts</div>
    </div>
    <div class="card">
      <div class="number">{{ summary.connections_24h.toLocaleString() }}</div>
      <div class="label">Connections, last 24 hours</div>
    </div>
  </section>
</template>

<style scoped>
.cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px;
}

.card {
  padding: 12px 16px;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: #fff;
}

.card.attention {
  border-color: #b3261e;
}

.number {
  font-size: 1.8rem;
  font-weight: 600;
}

.label {
  color: #555;
}
</style>
