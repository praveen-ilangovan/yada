// The one document preview, shared by every view: views open it with usePreview().open(document); it is shown over
// whichever view is current, and closing it returns focus to what opened it. Hosted by the root route.
import type { Document } from '@yada/core'
import { useMemo, useState, type ReactNode } from 'react'

import { PreviewContext } from '@/hooks/usePreview'
import { ViewerPreview } from '@/pages/ViewerPreview'

export function PreviewHost({ children }: { children: ReactNode }) {
  const [viewing, setViewing] = useState<Document | null>(null)
  const preview = useMemo(() => ({ open: setViewing }), [])
  return (
    <PreviewContext.Provider value={preview}>
      {children}
      {viewing && <ViewerPreview document={viewing} onClose={() => setViewing(null)} />}
    </PreviewContext.Provider>
  )
}
