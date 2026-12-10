<script setup lang="ts">
// The row of tabs that switches between the dashboard's sections. A tab can
// carry a number (open alerts, new devices) so activity in a section that is
// not open is still visible.
//
// Follows the standard accessible tabs pattern: screen readers announce the
// tabs as tabs, and the left and right arrow keys move between them.
export interface Tab {
  id: string
  label: string
  count: number
  countLabel: string // read aloud by screen readers, e.g. "3 open alerts"
}

const props = defineProps<{ tabs: Tab[]; modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [id: string] }>()

const buttons = ref<HTMLButtonElement[]>([])

function moveFocus(event: KeyboardEvent, index: number) {
  const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
  if (step === 0) return
  const next = (index + step + props.tabs.length) % props.tabs.length
  emit('update:modelValue', props.tabs[next].id)
  buttons.value[next]?.focus()
}
</script>

<template>
  <div class="tabs" role="tablist">
    <button
      v-for="(tab, index) in tabs"
      :id="`tab-${tab.id}`"
      :key="tab.id"
      ref="buttons"
      role="tab"
      :aria-selected="tab.id === modelValue"
      :aria-controls="`panel-${tab.id}`"
      :tabindex="tab.id === modelValue ? 0 : -1"
      :class="{ active: tab.id === modelValue }"
      @click="emit('update:modelValue', tab.id)"
      @keydown="moveFocus($event, index)"
    >
      {{ tab.label }}
      <span v-if="tab.count > 0" class="count" :aria-label="tab.countLabel">{{ tab.count }}</span>
    </button>
  </div>
</template>

<style scoped>
.tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 32px 0 20px;
  border-bottom: 1px solid #ccc;
}

button {
  margin-bottom: -1px;
  padding: 10px 16px;
  border: 1px solid transparent;
  border-radius: 6px 6px 0 0;
  background: none;
  font-size: 1rem;
  color: #555;
}

button:hover {
  background: #eee;
}

/* The open tab joins the page below it, like a folder tab. */
button.active {
  border-color: #ccc;
  border-bottom-color: #f6f6f4;
  background: #f6f6f4;
  color: #1a1a1a;
  font-weight: 600;
}

.count {
  display: inline-block;
  min-width: 1.4em;
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 999px;
  background: #b3261e;
  color: #fff;
  font-size: 0.8rem;
  font-weight: 600;
  text-align: center;
}
</style>
