// Nuxt 3 serves both the API (server/api/) and, from pass 3, the dashboard
// page, so there is no separate backend service to run.
export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  devtools: { enabled: false },
})
