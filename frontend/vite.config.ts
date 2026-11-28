import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwind()],
  server: {
    host: '127.0.0.1', port: 5173, strictPort: true,
    headers: {
      'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
      'X-Content-Type-Options': 'nosniff', 'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
    },
    proxy: Object.fromEntries(['/api', '/health', '/ready'].map(path => [
      path, { target: process.env.FABINSPECT_DEV_API ?? 'http://127.0.0.1:8000', changeOrigin: true }
    ]))
  },
  test: { environment: 'jsdom', include: ['tests/**/*.test.tsx'], restoreMocks: true },
})

