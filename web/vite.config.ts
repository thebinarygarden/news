import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // In development the page comes from vite and the briefing from the server.
  server: { port: 3000, proxy: { '/api': 'http://localhost:3001' } },
  build: {
    rollupOptions: {
      onwarn(warning, warn) {
        // flora keeps its "use client" directives in its build output. They mean
        // nothing in an SPA, so the warnings are silenced.
        if (warning.code === 'MODULE_LEVEL_DIRECTIVE') return;
        warn(warning);
      },
    },
  },
});
