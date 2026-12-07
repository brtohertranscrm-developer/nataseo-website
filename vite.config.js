import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const monitorProxy = {
  '/admin/projects': {
    target: 'http://127.0.0.1:8765',
    changeOrigin: false,
  },
}

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: monitorProxy,
  },
  preview: {
    proxy: monitorProxy,
  },
})
