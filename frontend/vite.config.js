import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the API is proxied so the session cookie stays same-origin.
const API = process.env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': { target: API, changeOrigin: false } },
  },
})
