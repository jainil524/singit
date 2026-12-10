import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue2';

// SINGIT_PORT and SINGIT_ENGINE let a second copy run next to the normal one (used for testing).
export default defineConfig({
  plugins: [vue()],
  server: {
    port: Number(process.env.SINGIT_PORT) || 8080,
    strictPort: true,
    proxy: {
      // The Python engine serves all /api routes
      '/api': { target: process.env.SINGIT_ENGINE || 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
});
