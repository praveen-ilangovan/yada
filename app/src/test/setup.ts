// Runs before every test file of the app: jest-dom's matchers (toBeInTheDocument, toHaveFocus…), a clean document,
// a fresh fake API and no drafts after each test, the app's API client replaced by one that talks to the fake API, a fake
// IntersectionObserver (jsdom has none; test/intersection.ts), a ResizeObserver that never fires, a matchMedia that
// answers as a desktop would, and the pointer capture and scrolling Radix's Select expects.
import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

import { resetDrafts } from '@/hooks/useDraft'

import { resetFakeApi } from './api'
import { FakeIntersectionObserver, resetIntersections } from './intersection'

vi.mock('@/client', async () => {
  const { createYadaClient } = await import('@yada/core')
  const { FAKE_API, fakeFetch } = await import('./api')
  return { client: createYadaClient({ baseUrl: FAKE_API, fetch: fakeFetch }) }
})

vi.stubGlobal('IntersectionObserver', FakeIntersectionObserver)
// Nor ResizeObserver, which tooltips use to place themselves: nothing is ever resized in jsdom.
vi.stubGlobal(
  'ResizeObserver',
  class {
    observe() {}
    unobserve() {}
    disconnect() {}
  },
)
// jsdom has no matchMedia either (the sidebar asks it whether the screen is narrow): every query is answered no, as
// on a desktop-width screen.
vi.stubGlobal('matchMedia', (query: string) => ({
  matches: false,
  media: query,
  onchange: null,
  addEventListener: () => {},
  removeEventListener: () => {},
  addListener: () => {},
  removeListener: () => {},
  dispatchEvent: () => false,
}))

// Nor pointer capture or scrolling into view, which Radix's Select uses as its list opens and is moved through.
Object.assign(Element.prototype, {
  hasPointerCapture: () => false,
  setPointerCapture: () => {},
  releasePointerCapture: () => {},
  scrollIntoView: () => {},
})

afterEach(() => {
  cleanup()
  resetFakeApi()
  resetIntersections()
  resetDrafts()
})
