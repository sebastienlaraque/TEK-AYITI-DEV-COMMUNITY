/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'

// 8001 : le port 8000 est utilisé par l'ancien projet tek-ayiti sur ce poste.
const backend = { target: 'http://127.0.0.1:8001', changeOrigin: false }
const api = { '/api': backend, '/ws': { ...backend, ws: true }, '/django-admin': backend, '/django-static': backend }

// Le proxy rend l'API disponible sur la même origine que le frontend (cookies HttpOnly + CSRF sans CORS).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      // Sources ESM de Monaco (le champ « exports » du paquet ne laisse pas importer ses fichiers .css).
      'monaco-esm': fileURLToPath(new URL('./node_modules/monaco-editor/esm/vs', import.meta.url)),
    },
  },
  // Sans cette exclusion, le pré-bundling de Vite casse l'import `?worker` de Monaco en mode dev
  // (« does not provide an export named 'default' ») et l'éditeur ne s'affiche pas.
  optimizeDeps: { exclude: ['monaco-editor', 'monaco-esm'] },
  server: { port: 5173, strictPort: true, proxy: api },
  // `vite preview` sert le build ; l'hôte du tunnel Cloudflare doit être autorisé.
  preview: { host: '127.0.0.1', port: 5173, strictPort: true, allowedHosts: ['.trycloudflare.com'], proxy: api },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    coverage: { provider: 'v8', include: ['src/**/*.{ts,tsx}'], exclude: ['src/test/**', 'src/main.tsx', '**/*.test.*'] },
  },
})
