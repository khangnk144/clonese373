import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { legacyPaletteRemap } from './vite-plugins/legacy-palette-remap-plugin';

const legacySrc = path.resolve(__dirname, '../web/src');

// Legacy files live outside this package root, so bare imports from them would
// otherwise resolve against ../web (a second React). Pin them to our own install.
const sharedPackages = ['react', 'react-dom', 'lucide-react', 'clsx', 'tailwind-merge'];
const own = (pkg: string) => path.resolve(__dirname, 'node_modules', pkg);

export default defineConfig({
  // optimize:false — Tailwind's lightningcss pass would turn `#FF6FA5/30` into oklab(...) before the palette
  // remap runs, hiding it from the hex matcher. Vite still minifies the CSS afterwards and keeps hex values.
  plugins: [react(), tailwindcss({ optimize: false }), legacyPaletteRemap()],
  resolve: {
    dedupe: sharedPackages,
    alias: [
      { find: '@legacy', replacement: legacySrc },
      ...sharedPackages.map((pkg) => ({ find: new RegExp(`^${pkg}(?=/|$)`), replacement: own(pkg) })),
    ],
  },
  server: {
    host: '127.0.0.1',
    port: 3001,
    strictPort: true,
    fs: { allow: [__dirname, legacySrc] },
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
});
