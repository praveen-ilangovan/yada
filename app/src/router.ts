// The app's routes (TanStack Router, code-based and type-safe; SPA only, ADR 0012). The root route renders the shell
// every view shares (pages/Shell.tsx); views are its children: the Library at `/`, All Collections at `/collections`,
// a collection at `/collections/$collectionId`, New session at `/sessions/new` and a session at `/sessions/$sessionId`.
import { createRootRoute, createRoute, createRouter, type RouterHistory } from '@tanstack/react-router'

import { CollectionPage } from '@/pages/CollectionPage'
import { CollectionsPage } from '@/pages/CollectionsPage'
import { LibraryPage } from '@/pages/LibraryPage'
import { NewSessionPage } from '@/pages/NewSessionPage'
import { NotFoundView } from '@/pages/NotFoundView'
import { SessionPage } from '@/pages/SessionPage'
import { Shell } from '@/pages/Shell'

// A path that is no view keeps the shell and shows NotFoundView, with the way back to the Library.
const rootRoute = createRootRoute({ component: Shell, notFoundComponent: NotFoundView })

/** A view's search in its URL (`?q=`): what is being searched for by name, if anything. */
export interface SearchParams {
  q?: string
}

/** Only a non-empty text is a search; anything else in the URL is ignored. */
function validateSearch(search: Record<string, unknown>): SearchParams {
  return typeof search.q === 'string' && search.q !== '' ? { q: search.q } : {}
}

const libraryRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  component: LibraryPage,
  validateSearch,
})

const collectionsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/collections',
  component: CollectionsPage,
  validateSearch,
})

const collectionRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/collections/$collectionId',
  component: CollectionPage,
  validateSearch,
})

const newSessionRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/sessions/new',
  component: NewSessionPage,
})

const sessionRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/sessions/$sessionId',
  component: SessionPage,
})

const routeTree = rootRoute.addChildren([
  libraryRoute,
  collectionsRoute,
  collectionRoute,
  newSessionRoute,
  sessionRoute,
])

/** The app's router: the browser's history unless another is given (tests use a memory history). Scroll positions
 * are restored on Back and Forward. */
export function createAppRouter(history?: RouterHistory) {
  return createRouter({ routeTree, history, scrollRestoration: true })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof createAppRouter>
  }
}
