// The app's TanStack Query client: the one cache of what has been read from the API (ADR 0012). It is a cache of
// queries, not a store of entities: when something changes, the queries that show it are invalidated and read again
// (queryKeys.ts says which).
import { QueryClient } from '@tanstack/react-query'

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // A failure is shown at once, as before; the queries that recover by themselves say how (useDocuments).
        retry: false,
      },
    },
  })
}
