<script setup lang="ts">
// The whole dashboard: one page, top to bottom: header, summary, alerts,
// devices on the local network, and internet addresses connecting in. Data is fetched from the API and fetched again every 5 seconds.
// Polling rather than a live push connection: Zeek writes a connection to
// its log only when the connection ends, so the data is never instant anyway.
const POLL_INTERVAL_MS = 5000

const { data: summary, refresh: refreshSummary, error } = await useFetch('/api/summary')
const { data: alerts, refresh: refreshAlerts } = await useFetch('/api/alerts')
const { data: devices, refresh: refreshDevices } = await useFetch('/api/devices')
const { data: inbound, refresh: refreshInbound } = await useFetch('/api/inbound')

// The time of the latest poll, in seconds like Zeek's timestamps. Passed to
// the sensor line so "3 minutes ago" keeps counting up even when no new
// traffic arrives.
const now = ref(Date.now() / 1000)

function refreshAll() {
  now.value = Date.now() / 1000
  refreshSummary()
  refreshAlerts()
  refreshDevices()
  refreshInbound()
}

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  timer = setInterval(refreshAll, POLL_INTERVAL_MS)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <main>
    <SensorStatus :latest-ts="summary?.latest_connection_ts ?? null" :now="now" />

    <p v-if="error" class="error-banner">
      Can't load data from the server: {{ error.data?.statusMessage ?? error.message }}
    </p>

    <SummaryCards v-if="summary" :summary="summary" />

    <h2>Alerts</h2>
    <p class="section-intro">
      Things worth your attention, each with what happened, why it matters and what to do.
    </p>
    <p v-if="alerts && alerts.length === 0" class="all-clear">
      No open alerts. Nothing unusual has been seen.
    </p>
    <AlertCard
      v-for="alert in alerts"
      :key="alert.id"
      :alert="alert"
      @changed="refreshAll"
    />

    <h2>Devices on your network</h2>
    <p class="section-intro">
      Phones, computers and other devices on your home network that this machine has
      seen. Click a name to rename a device you recognise; unnamed ones are marked New.
    </p>
    <DeviceList v-if="devices" :devices="devices" @changed="refreshAll" />

    <h2>Connecting in from the internet</h2>
    <p class="section-intro">
      Addresses outside your network that opened connections to this machine in the last
      7 days, such as players joining a game server or someone probing it. Nothing to do
      here unless an alert above says so.
    </p>
    <InboundList v-if="inbound" :visitors="inbound" />
  </main>
</template>

<style scoped>
.all-clear {
  padding: 16px;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: #fff;
}
</style>
