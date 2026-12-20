import path from 'path';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

const rawPort = process.env.PORT;
const port = rawPort ? Number(rawPort) : undefined;

if (port !== undefined && (Number.isNaN(port) || port <= 0)) {
  throw new Error(`Invalid PORT value: "${rawPort}"`);
}

const basePath = process.env.BASE_PATH || '/';

export default defineConfig({
  base: basePath,
  plugins: [
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, 'src'),
      '@assets': path.resolve(
        import.meta.dirname,
        '..',
        '..',
        'attached_assets',
      ),
    },
    dedupe: ['react', 'react-dom'],
  },
  root: path.resolve(import.meta.dirname),
  build: {
    outDir: path.resolve(import.meta.dirname, 'dist/public'),
    emptyOutDir: true,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'vendor-react', test: /[\\/]node_modules[\\/](?:react|react-dom|scheduler|wouter)[\\/]/ },
            { name: 'vendor-motion', test: /[\\/]node_modules[\\/]framer-motion[\\/]/ },
            { name: 'vendor-charts', test: /[\\/]node_modules[\\/](?:recharts|d3-[^\\/]+)[\\/]/ },
            { name: 'vendor-ui', test: /[\\/]node_modules[\\/](?:@radix-ui|lucide-react|@tanstack)[\\/]/ },
          ],
        },
      },
    },
  },
  server: {
    port,
    strictPort: true,
    host: '127.0.0.1',
    fs: {
      strict: true,
    },
  },
  preview: {
    port,
    host: '127.0.0.1',
  },
});
