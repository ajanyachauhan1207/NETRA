import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const API_TARGET = process.env.VITE_NETRA_API_URL || 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/health': API_TARGET,
      '/task': API_TARGET,
      '/plan': API_TARGET,
      '/jobs': API_TARGET,
      '/workspace': API_TARGET,
      '/memory': API_TARGET,
      '/graph': API_TARGET,
      '/metrics': API_TARGET,
      '/router': API_TARGET,
      '/plugins': API_TARGET,
      '/templates': API_TARGET,
      '/approvals': API_TARGET,
      '/schedules': API_TARGET,
      '/webhooks': API_TARGET,
      '/admin': API_TARGET,
    },
  },
});
