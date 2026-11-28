import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// The API runs on port 8010 (see README). The proxy makes /api and its websocket same-origin, so no CORS.
const api = process.env.VITE_API_TARGET ?? 'http://127.0.0.1:8010'

export default defineConfig({
  plugins: [react()],
  test: { environment: 'node', include: ['src/**/*.test.ts'] },
  server: { proxy: { '/api': { target: api, ws: true, changeOrigin: true } } },
})
