<script setup lang="ts">
// The addresses marked "This was me", with a way to undo each. Folded away
// under the alerts: it is rarely needed, but "this was me" is permanent, so
// there has to be a way to see and reverse it.
const props = defineProps<{
  silenced: { id: number; kind: string; orig_h: string; created: number; user_label: string | null }[]
}>()
const emit = defineEmits<{ changed: [] }>()

const message = ref('')

const KIND_NAMES: Record<string, string> = { port_scan: 'Port scans' }

async function alertAgain(id: number) {
  try {
    await $fetch(`/api/suppressions/${id}`, { method: 'DELETE' })
    emit('changed')
  } catch (error: any) {
    message.value = error.data?.statusMessage ?? 'Could not save. Try again.'
  }
}
</script>

<template>
  <details class="silenced">
    <summary>Addresses you marked "This was me" ({{ props.silenced.length }})</summary>
    <p class="section-intro">
      Watchdog doesn't alert about these, because you said the activity was yours.
      It never blocks anything: these addresses can still connect as normal. If you no
      longer use one, or you're not sure it was you after all, start alerting about it
      again.
    </p>
    <ul>
      <li v-for="item in props.silenced" :key="item.id">
        <div>
          <strong>{{ item.user_label ?? item.orig_h }}</strong>
          <code v-if="item.user_label" class="meta">{{ item.orig_h }}</code>
          <div class="meta">
            {{ KIND_NAMES[item.kind] ?? item.kind }}, since {{ formatTime(item.created) }}
          </div>
        </div>
        <button @click="alertAgain(item.id)">Alert me again</button>
      </li>
    </ul>
    <p v-if="message" class="error-banner">{{ message }}</p>
  </details>
</template>

<style scoped>
.silenced {
  margin-top: 32px;
}

summary {
  cursor: pointer;
  color: #555;
}

ul {
  list-style: none;
  padding: 0;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: #fff;
}

li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
}

li + li {
  border-top: 1px solid #eee;
}

code {
  margin-left: 8px;
}
</style>
