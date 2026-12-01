import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // A fixed port: the dev server fails instead of moving to another port if 5174 is taken.
  server: {
    port: 5174,
    strictPort: true,
    // The API (`make app` serves it on 127.0.0.1:8174), on the same origin as the app.
    proxy: { '/api': 'http://127.0.0.1:8174' },
  },
})
