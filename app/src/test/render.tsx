// Rendering a page as the app does: inside the data provider (query cache and processing refresh), with a cache of
// its own for each test.
import { render, type RenderResult } from '@testing-library/react'
import type { ReactElement } from 'react'

import { DataProvider } from '@/data/DataProvider'
import { createQueryClient } from '@/data/queryClient'

export function renderWithData(ui: ReactElement): RenderResult {
  return render(<DataProvider client={createQueryClient()}>{ui}</DataProvider>)
}
