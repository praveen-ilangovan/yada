// Runs before every test file of the app: jest-dom's matchers (toBeInTheDocument, toHaveFocus…), a clean document
// and a fresh fake API after each test, the app's API client replaced by one that talks to the fake API, and a fake
// IntersectionObserver (jsdom has none; test/intersection.ts).
import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

import { resetFakeApi } from './api'
import { FakeIntersectionObserver, resetIntersections } from './intersection'

vi.mock('@/client', async () => {
  const { createYadaClient } = await import('@yada/core')
  const { FAKE_API, fakeFetch } = await import('./api')
  return { client: createYadaClient({ baseUrl: FAKE_API, fetch: fakeFetch }) }
})

vi.stubGlobal('IntersectionObserver', FakeIntersectionObserver)

afterEach(() => {
  cleanup()
  resetFakeApi()
  resetIntersections()
})
