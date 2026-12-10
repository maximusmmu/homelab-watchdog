<script setup lang="ts">
// One alert: the three plain-language explanations first, the evidence
// hidden behind a button for anyone who wants to look closer.
const props = defineProps<{
  alert: {
    id: number
    ts: number
    kind: string
    severity: string
    title: string
    what_happened: string
    why_it_matters: string
    what_to_do: string
  }
}>()
const emit = defineEmits<{ changed: [] }>()

const showRaw = ref(false)
const confirmingThisWasMe = ref(false)
const message = ref('')

// Both buttons clear the alert; they differ in what happens next time.
//   Dismiss:     "I've seen this." Watchdog keeps watching, and the same
//                activity will raise a new alert.
//   This was me: "I caused this." Watchdog stops alerting about it from
//                that address for good, so it explains and asks first.
async function post(action: 'acknowledge' | 'suppress') {
  try {
    await $fetch(`/api/alerts/${props.alert.id}/${action}`, { method: 'POST' })
    emit('changed')
  } catch (error: any) {
    message.value = error.data?.statusMessage ?? 'Could not save. Try again.'
  }
}
</script>

<template>
  <article class="alert">
    <header>
      <span class="badge" :class="alert.severity.toLowerCase()">{{ alert.severity }}</span>
      <h3>{{ alert.title }}</h3>
      <span class="meta">{{ formatTime(alert.ts) }}</span>
    </header>

    <dl class="explanation">
      <dt>What happened</dt>
      <dd>{{ alert.what_happened }}</dd>
      <dt>Why it matters</dt>
      <dd>{{ alert.why_it_matters }}</dd>
      <dt>What to do</dt>
      <dd>{{ alert.what_to_do }}</dd>
    </dl>

    <div class="actions">
      <button @click="post('acknowledge')">Dismiss</button>
      <!-- Only a port scan has a source to stop alerting about. A new device
           alert is resolved by naming the device instead. -->
      <button
        v-if="alert.kind === 'port_scan'"
        :aria-expanded="confirmingThisWasMe"
        @click="confirmingThisWasMe = true"
      >
        This was me
      </button>
      <button :aria-expanded="showRaw" @click="showRaw = !showRaw">
        {{ showRaw ? 'Hide the raw log' : 'Show the raw log' }}
      </button>
    </div>

    <div v-if="confirmingThisWasMe" class="explainer" role="group" aria-label="Confirm this was me">
      <p class="question">Did you cause this yourself?</p>
      <p>
        Choose this only if the activity was you, for example if you scanned your own
        machine to test it. The alert will be cleared, and <strong>alerts like this from the
        same address will not be shown again</strong>, even if it happens again. You can
        undo this later from the list at the bottom of the alerts.
      </p>
      <p>
        If it wasn't you, or you're not sure, use <strong>Dismiss</strong> instead. That
        clears this alert but keeps watching, so you will be told if it happens again.
      </p>
      <div class="actions">
        <button class="primary" @click="post('suppress')">Yes, this was me</button>
        <button @click="confirmingThisWasMe = false">Cancel</button>
      </div>
    </div>

    <p v-if="message" class="error-banner">{{ message }}</p>

    <RawLog v-if="showRaw" :alert-id="alert.id" />
  </article>
</template>

<style scoped>
.alert {
  margin-bottom: 16px;
  padding: 16px 20px;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: #fff;
}

header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 12px;
}

h3 {
  margin: 0;
  font-size: 1.1rem;
}

/* The explanations are the point of the project, so they get the largest
   body text on the page; the labels are small and quiet beside them. */
.explanation {
  margin: 12px 0 16px;
}

dt {
  margin-top: 10px;
  font-size: 0.8rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #555;
}

dd {
  margin: 0;
  font-size: 1.05rem;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

/* Shown after "This was me": explains what it does before anything is saved. */
.explainer {
  margin-top: 12px;
  padding: 12px 16px;
  border: 1px solid #c9a227;
  border-radius: 6px;
  background: #fff8e1;
}

.explainer p {
  margin: 0 0 10px;
}

.explainer .question {
  font-weight: 600;
}

button.primary {
  border-color: #1a1a1a;
  background: #1a1a1a;
  color: #fff;
}

button.primary:hover {
  background: #333;
}
</style>
