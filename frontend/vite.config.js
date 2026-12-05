import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const root = dirname(fileURLToPath(import.meta.url));

// Multi-page app: landing / school picker (index.html), campus overview (campus.html),
// 3D map (map.html), admin console (admin.html). Flask serves the same pages from dist/ (backend/app.py).
export default defineConfig({
  server: {
    port: 5173,
    // During development the browser talks only to Vite; /api is forwarded to Flask.
    proxy: {
      // 127.0.0.1 rather than localhost: Node may resolve localhost to IPv6 (::1) where Flask is not listening.
      '/api': { target: 'http://127.0.0.1:5000', changeOrigin: false },
    },
  },
  build: {
    rollupOptions: {
      input: {
        index: resolve(root, 'index.html'),
        campus: resolve(root, 'campus.html'),
        map: resolve(root, 'map.html'),
        admin: resolve(root, 'admin.html'),
      },
    },
  },
});
