import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const api = process.env.VITE_API_PROXY ?? 'http://127.0.0.1:8765'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: Object.fromEntries(
      ['/companies', '/debate', '/evidence', '/integrity', '/portfolio', '/calibration', '/runs', '/presets', '/feed', '/analysis', '/glossary', '/health'].map(
        (p) => [p, { target: api, changeOrigin: true, bypass: (req: { headers: { accept?: string } }) => (req.headers.accept?.includes('text/html') ? '/index.html' : undefined) }],
      ),
    ),
  },
})
