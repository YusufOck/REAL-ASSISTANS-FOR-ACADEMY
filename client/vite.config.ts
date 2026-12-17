import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path' // <-- Bunu ekle

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy: { '/backend': { target: 'http://127.0.0.1:9000', changeOrigin: true, rewrite: (path) => path.replace(/^\/backend/, '') } } },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"), // <-- BU SATIR ÇOK ÖNEMLİ
    },
  },
})
