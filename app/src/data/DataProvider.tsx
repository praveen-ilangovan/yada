// The query cache every view reads from. Mounted once, around the router, so it lives across every navigation (and
// around the routed app in tests, with a cache of its own). The processing refresh is the root route's.
import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'

import { createQueryClient } from './queryClient'

interface Props {
  children: ReactNode
  /** The cache to use; a new one when not given (tests give their own). */
  client?: QueryClient
}

export function DataProvider({ children, client }: Props) {
  const [queryClient] = useState(() => client ?? createQueryClient())
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
}
