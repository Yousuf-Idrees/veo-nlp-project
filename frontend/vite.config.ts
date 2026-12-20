import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The app talks only to the VEO backend. /api is proxied so the browser never needs
// CORS or keys. Override the target with VEO_BACKEND=http://host:port.
const backend = process.env.VEO_BACKEND ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': backend } },
  preview: { proxy: { '/api': backend } },
})
