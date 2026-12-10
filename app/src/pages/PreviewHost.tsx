// The one document preview, shared by every view: views open a document with usePreview().open(document), or a cited
// source with openSource(source) (the evidence viewer); it is shown over whichever view is current, and closing it
// returns focus to what opened it. Hosted by the root route.
import type { Document, Source } from '@yada/core'
import { useMemo, useState, type ReactNode } from 'react'

import { PreviewContext } from '@/hooks/usePreview'
import { EvidencePreview, ViewerPreview } from '@/pages/ViewerPreview'

type Viewing = { document: Document } | { source: Source }

export function PreviewHost({ children }: { children: ReactNode }) {
  const [viewing, setViewing] = useState<Viewing | null>(null)
  const preview = useMemo(
    () => ({
      open: (document: Document) => setViewing({ document }),
      openSource: (source: Source) => setViewing({ source }),
    }),
    [],
  )
  const close = () => setViewing(null)
  return (
    <PreviewContext.Provider value={preview}>
      {children}
      {viewing &&
        ('document' in viewing ? (
          <ViewerPreview document={viewing.document} onClose={close} />
        ) : (
          // A new key for each source: the viewer starts afresh, at the source.
          <EvidencePreview key={`${viewing.source.document_id}/${viewing.source.key}`} source={viewing.source} onClose={close} />
        ))}
    </PreviewContext.Provider>
  )
}
