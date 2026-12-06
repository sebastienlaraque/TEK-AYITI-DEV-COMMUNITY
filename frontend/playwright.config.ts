import { defineConfig, devices } from '@playwright/test'

/**
 * Tests de bout en bout sur l'application lancée (vite preview + API), navigateur Edge installé sur le poste.
 * Lancer : npm run build ; npx vite preview (dans un autre terminal) ; npm run e2e
 * Parcours exercice réel : python manage.py seed_demo --reset-student, puis E2E_PASSWORD et E2E_BASE_URL (HTTPS).
 */
export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  fullyParallel: true,
  workers: 2, // chaque test lance Edge : au-delà, le poste sature et les pages expirent
  reporter: [['list']],
  use: { baseURL: process.env.E2E_BASE_URL ?? 'http://127.0.0.1:5173', channel: 'msedge', screenshot: 'only-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Edge'], channel: 'msedge' } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, channel: 'msedge' } },
  ],
})
