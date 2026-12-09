<script setup lang="ts">
// Header: the tool's name and one line saying whether the sensor is alive.
const props = defineProps<{ latestTs: number | null; now: number }>()

// A home machine almost always has some traffic (at least device discovery
// broadcasts) every few minutes. Ten minutes of silence most likely means
// Zeek or the ingester has stopped, not that the network went quiet.
const STALE_AFTER_SECONDS = 10 * 60

const stale = computed(
  () => props.latestTs === null || props.now - props.latestTs > STALE_AFTER_SECONDS,
)
</script>

<template>
  <header>
    <h1>Homelab Watchdog</h1>
    <p v-if="latestTs === null" class="status stale">
      Sensor: no traffic recorded yet. Check that Zeek and the ingester are running.
    </p>
    <p v-else-if="stale" class="status stale">
      Sensor: last traffic recorded {{ timeAgo(latestTs, now) }}. Check that Zeek and the
      ingester are running.
    </p>
    <p v-else class="status">Sensor: working, last traffic recorded {{ timeAgo(latestTs, now) }}</p>
  </header>
</template>

<style scoped>
h1 {
  font-size: 1.6rem;
  margin: 0;
}

.status {
  margin: 4px 0 24px;
  color: #555;
}

.status.stale {
  color: #9a5b00;
  font-weight: 600;
}
</style>
