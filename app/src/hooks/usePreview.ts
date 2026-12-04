// Opening a document in the shared preview, from any view, or a cited source (the evidence viewer: the source's
// document, at the source). The preview itself is hosted once, by the root route (pages/PreviewHost.tsx), so every view
// opens the same one, and an answer's citations and the analysis panel's sources open the same viewer.
import type { Document, Source } from '@yada/core'
import { createContext, useContext } from 'react'

export interface Preview {
  /** Show `document` in the preview, over the current view. */
  open: (document: Document) => void
  /** Show `source`'s document at the source, over the current view. */
  openSource: (source: Source) => void
}

export const PreviewContext = createContext<Preview | null>(null)

export function usePreview(): Preview {
  const preview = useContext(PreviewContext)
  if (preview === null) throw new Error('usePreview is used outside the PreviewHost (the root route provides it)')
  return preview
}
