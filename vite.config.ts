import fs from 'fs';
import path from 'path';
import {defineConfig} from 'vite';

export default defineConfig(() => {
  return {
    plugins: [
      // Ensures /downloads/*.iso and /downloads/*.txt always serve with
      // explicit Content-Disposition: attachment and nosniff headers so
      // browser downloads never fail or render inline.
      {
        name: 'har-downloads-headers',
        configureServer(server) {
          server.middlewares.use('/downloads', (req, res, next) => {
            const rawUrl = (req.url || '/').split('?')[0];
            const filename = path.basename(rawUrl);
            if (filename.endsWith('.iso')) {
              res.setHeader('Content-Type', 'application/octet-stream');
              res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
              res.setHeader('X-Content-Type-Options', 'nosniff');
            } else if (filename.endsWith('.txt')) {
              res.setHeader('Content-Type', 'text/plain; charset=utf-8');
              res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
              res.setHeader('X-Content-Type-Options', 'nosniff');
            }
            next();
          });
        },
      },
      // Copies src/assets into dist/ so root-relative URLs still resolve
      // in production builds. Do not remove.
      {
        name: 'copy-unbundled-src-assets',
        apply: 'build',
        closeBundle(error?: Error): void {
          if (error) {
            return;
          }
          const distDir = path.resolve(__dirname, 'dist');
          const srcAssets = path.resolve(__dirname, 'src/assets');
          const distAssets = path.resolve(distDir, 'src/assets');
          if (fs.existsSync(distDir) && fs.existsSync(srcAssets)) {
            fs.cpSync(srcAssets, distAssets, {recursive: true, force: true});
          }
        },
      },
    ],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    server: {
      // HMR is disabled in AI Studio via DISABLE_HMR env var.
      hmr: process.env.DISABLE_HMR !== 'true',
      watch: process.env.DISABLE_HMR === 'true' ? null : {},
    },
  };
});
