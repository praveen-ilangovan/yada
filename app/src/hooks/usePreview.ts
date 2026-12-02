// Opening a document in the shared preview, from any view. The preview itself is hosted once, by the root route
// (pages/PreviewHost.tsx), so every view opens the same one.
import type { Document } from '@yada/core'
import { createContext, useContext } from 'react'

export interface Preview {
  /** Show `document` in the preview, over the current view. */
  open: (document: Document) => void
}

export const PreviewContext = createContext<Preview | null>(null)

export function usePreview(): Preview {
  const preview = useContext(PreviewContext)
  if (preview === null) throw new Error('usePreview is used outside the PreviewHost (the root route provides it)')
  return preview
}
