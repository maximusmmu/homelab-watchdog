<script setup lang="ts">
// The whole dashboard. The header and the four summary numbers are always
// shown; the three sections below them (alerts, devices on the local network,
// internet addresses connecting in) are tabs, each with a number for activity
// waiting there.
//
// Data is fetched from the API and fetched again every 5 seconds. Polling
// rather than a live push connection: Zeek writes a connection to its log
// only when the connection ends, so the data is never instant anyway.
const POLL_INTERVAL_MS = 5000

const { data: summary, refresh: refreshSummary, error } = await useFetch('/api/summary')
const { data: alerts, refresh: refreshAlerts } = await useFetch('/api/alerts')
const { data: devices, refresh: refreshDevices } = await useFetch('/api/devices')
const { data: inbound, refresh: refreshInbound } = await useFetch('/api/inbound')
const { data: silenced, refresh: refreshSilenced } = await useFetch('/api/suppressions')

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
  refreshSilenced()
}

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  timer = setInterval(refreshAll, POLL_INTERVAL_MS)
})
onUnmounted(() => clearInterval(timer))

// --- Tabs --------------------------------------------------------------------

const TAB_IDS = ['alerts', 'network', 'internet']

// The open tab is kept in the address bar (…/#network), so reloading the
// page keeps you on the same tab.
const fromAddressBar = location.hash.slice(1)
const activeTab = ref(TAB_IDS.includes(fromAddressBar) ? fromAddressBar : 'alerts')
watch(activeTab, (tab) => history.replaceState(history.state, '', `#${tab}`))

// "New" on the internet tab means addresses this browser has not shown you
// yet. The ones already shown are remembered in the browser's own storage,
// so the count survives a reload, but each browser keeps its own list.
const SEEN_KEY = 'homelab-watchdog:internet-addresses-seen'
const seenAddresses = ref(new Set<string>(JSON.parse(localStorage.getItem(SEEN_KEY) ?? '[]')))

// While the internet tab is open, everything on it counts as seen. Only the
// addresses currently listed are kept, so the stored list stays short.
watch(
  [activeTab, inbound],
  () => {
    if (activeTab.value !== 'internet' || !inbound.value) return
    seenAddresses.value = new Set(inbound.value.map((visitor) => visitor.address))
    localStorage.setItem(SEEN_KEY, JSON.stringify([...seenAddresses.value]))
  },
  { immediate: true },
)

function plural(n: number, one: string, many: string) {
  return `${n} ${n === 1 ? one : many}`
}

const tabs = computed(() => {
  const openAlerts = summary.value?.open_alerts ?? 0
  const newDevices = (devices.value ?? []).filter((device) => device.status === 'unknown').length
  const newAddresses = (inbound.value ?? []).filter(
    (visitor) => !seenAddresses.value.has(visitor.address),
  ).length
  return [
    { id: 'alerts', label: 'Alerts', count: openAlerts,
      countLabel: plural(openAlerts, 'open alert', 'open alerts') },
    { id: 'network', label: 'Your network', count: newDevices,
      countLabel: plural(newDevices, 'new device', 'new devices') },
    { id: 'internet', label: 'From the internet', count: newAddresses,
      countLabel: plural(newAddresses, 'new address', 'new addresses') },
  ]
})
</script>

<template>
  <main>
    <SensorStatus :latest-ts="summary?.latest_connection_ts ?? null" :now="now" />

    <p v-if="error" class="error-banner">
      Can't load data from the server: {{ error.data?.statusMessage ?? error.message }}
    </p>

    <SummaryCards v-if="summary" :summary="summary" />

    <TabBar v-model="activeTab" :tabs="tabs" />

    <!-- v-show rather than v-if: a hidden tab keeps its state, such as an
         open raw log or a half-typed device name. -->
    <section v-show="activeTab === 'alerts'" id="panel-alerts" role="tabpanel" aria-labelledby="tab-alerts">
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
      <SilencedList v-if="silenced?.length" :silenced="silenced" @changed="refreshAll" />
    </section>

    <section v-show="activeTab === 'network'" id="panel-network" role="tabpanel" aria-labelledby="tab-network">
      <p class="section-intro">
        Phones, computers and other devices on your home network that this machine has
        seen. Click a name to rename a device you recognise; unnamed ones are marked New.
      </p>
      <DeviceList v-if="devices" :devices="devices" @changed="refreshAll" />
    </section>

    <section v-show="activeTab === 'internet'" id="panel-internet" role="tabpanel" aria-labelledby="tab-internet">
      <p class="section-intro">
        Addresses outside your network that opened connections to this machine in the last
        7 days, such as players joining a game server or someone probing it. Nothing to do
        here unless an alert says so.
      </p>
      <InboundList v-if="inbound" :visitors="inbound" />
    </section>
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
