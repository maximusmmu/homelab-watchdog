// Nuxt 3 serves both the API (server/api/) and the dashboard page
// (pages/index.vue), so there is no separate backend service to run.
export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  devtools: { enabled: false },

  // The dashboard is rendered in the browser only. It is one page that
  // reloads its data every 5 seconds, so rendering it on the server first
  // gains nothing, and browser-only rendering means times are always shown
  // in the viewer's own time zone.
  ssr: false,

  css: ['~/assets/main.css'],
  app: {
    head: { title: 'Homelab Watchdog' },
  },
})
