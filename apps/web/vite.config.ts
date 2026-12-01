import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const apiProxyTarget = process.env.AXPLM_DEV_API_URL ?? 'http://localhost:8000';
if (process.env.AXPLM_E2E_DEBUG === 'true') console.info(`AX-PLM API proxy: ${apiProxyTarget}`);

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': apiProxyTarget,
      '/health': apiProxyTarget,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
  },
});
