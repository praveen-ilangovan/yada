// What every view's data comes from: the query cache, and the processing refresh that keeps it current. Mounted once,
// around the whole app (and around a page in its tests).
import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'

import { createQueryClient } from './queryClient'
import { useProcessingRefresh } from './useProcessingRefresh'

interface Props {
  children: ReactNode
  /** The cache to use; a new one when not given (tests give their own). */
  client?: QueryClient
}

export function DataProvider({ children, client }: Props) {
  const [queryClient] = useState(() => client ?? createQueryClient())
  return (
    <QueryClientProvider client={queryClient}>
      <ProcessingRefresh />
      {children}
    </QueryClientProvider>
  )
}

function ProcessingRefresh() {
  useProcessingRefresh()
  return null
}
