import react from '@vitejs/plugin-react';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, import.meta.dirname, 'VITE_');
  const proxy = { '/api': env.VITE_API_TARGET || 'http://127.0.0.1:8000' };
  const allowedHosts = (env.VITE_ALLOWED_HOSTS || '').split(',').filter(Boolean);
  return {
    plugins: [react()],
    server: { port: 5173, strictPort: true, proxy, allowedHosts },
    preview: { port: 4173, strictPort: true, proxy, allowedHosts },
    test: {
      environment: 'jsdom',
      setupFiles: './src/test-setup.js',
      include: ['src/**/*.test.{js,jsx}'],
    },
  };
});
