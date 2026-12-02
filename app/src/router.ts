// The app's routes (TanStack Router, code-based and type-safe; SPA only, ADR 0012). The root route renders the shell
// every view shares (pages/Shell.tsx); views are its children. For now there is one, the Library at `/`.
import { createRootRoute, createRoute, createRouter, type RouterHistory } from '@tanstack/react-router'

import { LibraryPage } from '@/pages/LibraryPage'
import { NotFoundView } from '@/pages/NotFoundView'
import { Shell } from '@/pages/Shell'

// A path that is no view keeps the shell and shows NotFoundView, with the way back to the Library.
const rootRoute = createRootRoute({ component: Shell, notFoundComponent: NotFoundView })

const libraryRoute = createRoute({ getParentRoute: () => rootRoute, path: '/', component: LibraryPage })

const routeTree = rootRoute.addChildren([libraryRoute])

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
