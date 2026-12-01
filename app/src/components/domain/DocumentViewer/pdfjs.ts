// PDF.js, loaded once and only when a PDF is opened: the legacy build (for wider browser support), its worker, and
// its viewer components. Everything is served by the app itself: the worker is bundled, and the assets are at
// /pdfjs/ (vite.config.ts), so rendering needs no network beyond the document's own file.
import workerUrl from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'

export const PDFJS_ASSETS = {
  cMapUrl: '/pdfjs/cmaps/',
  cMapPacked: true,
  standardFontDataUrl: '/pdfjs/standard_fonts/',
  wasmUrl: '/pdfjs/wasm/',
  iccUrl: '/pdfjs/iccs/',
} as const

let loading: Promise<{
  pdfjs: typeof import('pdfjs-dist/legacy/build/pdf.mjs')
  viewer: typeof import('pdfjs-dist/legacy/web/pdf_viewer.mjs')
}> | null = null

export function loadPdfjs() {
  loading ??= (async () => {
    const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs')
    pdfjs.GlobalWorkerOptions.workerSrc = workerUrl
    // The viewer components find the library here (they are built to share the page's copy of it).
    ;(globalThis as { pdfjsLib?: unknown }).pdfjsLib = pdfjs
    const viewer = await import('pdfjs-dist/legacy/web/pdf_viewer.mjs')
    return { pdfjs, viewer }
  })()
  return loading
}
