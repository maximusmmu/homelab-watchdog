<script setup lang="ts">
// The device inventory: one bordered row per device. Clicking a device's
// name opens a box to rename it.
interface Device {
  address: string
  user_label: string | null
  first_seen: number
  status: string
}
defineProps<{ devices: Device[] }>()
const emit = defineEmits<{ changed: [] }>()

// Which device is being renamed, and the text typed so far. Kept here rather
// than on each row so the page refreshing every 5 seconds does not wipe out
// what the operator is typing.
const editing = ref<string | null>(null)
const draft = ref('')
const message = ref('')

function startEditing(device: Device) {
  editing.value = device.address
  draft.value = device.user_label ?? ''
  message.value = ''
}

async function save(address: string) {
  try {
    // Addresses go in the URL, and IPv6 addresses contain colons, so encode.
    await $fetch(`/api/devices/${encodeURIComponent(address)}/label`, {
      method: 'POST',
      body: { label: draft.value },
    })
    editing.value = null
    emit('changed')
  } catch (error: any) {
    message.value = error.data?.statusMessage ?? 'Could not save. Try again.'
  }
}
</script>

<template>
  <p v-if="devices.length === 0" class="section-intro">No devices seen yet.</p>
  <ul v-else class="devices">
    <li v-for="device in devices" :key="device.address">
      <form v-if="editing === device.address" class="rename" @submit.prevent="save(device.address)">
        <label :for="`name-${device.address}`" class="meta">Name for {{ device.address }}</label>
        <input
          :id="`name-${device.address}`"
          v-model="draft"
          maxlength="100"
          placeholder="e.g. Living room TV"
          autofocus
          @keydown.esc="editing = null"
        >
        <button type="submit">Save</button>
        <button type="button" @click="editing = null">Cancel</button>
        <p v-if="message" class="error-banner">{{ message }}</p>
      </form>

      <template v-else>
        <button class="name" title="Click to rename" @click="startEditing(device)">
          {{ device.user_label ?? device.address }}
        </button>
        <span v-if="device.status === 'unknown'" class="badge new">New</span>
        <!-- Once named, the address moves to the small grey detail line;
             before that it is already the name, so it is not repeated. -->
        <span v-if="device.user_label" class="meta address">{{ device.address }}</span>
        <span class="meta">first seen {{ formatTime(device.first_seen) }}</span>
      </template>
    </li>
  </ul>
</template>

<style scoped>
.devices {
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

/* The name looks like a link, so it reads as something to click. */
.name {
  padding: 0;
  border: none;
  background: none;
  font-size: 1rem;
  font-weight: 600;
  color: #1f5fa8;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.name:hover {
  background: none;
  color: #123f73;
}

.address {
  font-family: ui-monospace, Consolas, monospace;
}

.rename {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.rename label {
  width: 100%;
}

input {
  flex: 1;
  min-width: 180px;
  padding: 6px 8px;
  font: inherit;
  border: 1px solid #888;
  border-radius: 4px;
}
</style>
