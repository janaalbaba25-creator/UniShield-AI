import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import { resolveApiBase } from './src/config/apiBase';

export default defineConfig(({ mode }) => {
  if (mode === 'production') {
    const env = loadEnv(mode, process.cwd(), 'VITE_');
    resolveApiBase(process.env.VITE_API_URL ?? env.VITE_API_URL, false);
  }
  return { plugins: [react()], server: { port: 5173 } };
});
