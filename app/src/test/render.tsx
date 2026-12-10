// Rendering the app as it runs, at a given path: the real routes (with the shell every view shares: the navbar, the
// processing refresh and the shared preview), in memory instead of the browser's history, with a cache of its own for
// each test.
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import { render, type RenderResult } from '@testing-library/react'

import { DataProvider } from '@/data/DataProvider'
import { createQueryClient } from '@/data/queryClient'
import { createAppRouter } from '@/router'

export async function renderApp(path = '/'): Promise<RenderResult & { router: ReturnType<typeof createAppRouter> }> {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }))
  await router.load()
  const result = render(
    <DataProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </DataProvider>,
  )
  return { ...result, router }
}
