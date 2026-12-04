import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // Forward every /api call to the Flask backend so the browser sees one origin.
    proxy: { '/api': 'http://localhost:5000' },
  },
})
