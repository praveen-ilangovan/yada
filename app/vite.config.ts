/// <reference types="vitest/config" />
import { cpSync, createReadStream, statSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

// PDF.js's runtime assets: character maps, standard fonts, WebAssembly decoders and colour profiles. They are served
// from the installed package at /pdfjs/… (and copied into the build), so the PDF viewer needs no network: nothing is
// fetched from a CDN, and nothing is copied into the repository.
const PDFJS = dirname(createRequire(import.meta.url).resolve('pdfjs-dist/package.json'))
const PDFJS_ASSETS = ['cmaps', 'standard_fonts', 'wasm', 'iccs']

function pdfjsAssets(): Plugin {
  let outDir = ''
  return {
    name: 'yada-pdfjs-assets',
    configResolved(config) {
      outDir = resolve(config.root, config.build.outDir)
    },
    configureServer(server) {
      server.middlewares.use('/pdfjs', (request, response, next) => {
        const file = resolve(PDFJS, `.${decodeURIComponent((request.url ?? '').split('?')[0])}`)
        const [folder] = relative(PDFJS, file).split(sep)
        if (!file.startsWith(PDFJS + sep) || !PDFJS_ASSETS.includes(folder)) return next()
        try {
          if (!statSync(file).isFile()) return next()
        } catch {
          return next()
        }
        if (file.endsWith('.wasm')) response.setHeader('Content-Type', 'application/wasm')
        createReadStream(file).pipe(response)
      })
    },
    closeBundle() {
      for (const folder of PDFJS_ASSETS) cpSync(join(PDFJS, folder), join(outDir, 'pdfjs', folder), { recursive: true })
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), pdfjsAssets()],
  // `@/` is `src/` (the alias shadcn/ui's components use).
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // A fixed port: the dev server fails instead of moving to another port if 5174 is taken.
  server: {
    port: 5174,
    strictPort: true,
    // The API (`make app` serves it on 127.0.0.1:8174), on the same origin as the app.
    proxy: { '/api': 'http://127.0.0.1:8174' },
  },
  // Tests (Vitest): in a simulated browser (jsdom), with Testing Library's matchers and the fake API (src/test/).
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})
