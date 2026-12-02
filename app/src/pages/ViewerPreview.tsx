// The shared document preview (hosted once by PreviewHost, opened with usePreview().open): DocumentViewer in a floating
// panel over the blurred app, like macOS Quick Look. A lightweight preview, not a document reader. The
// panel, the backdrop and closing (the X, a click outside, Escape) belong here, not to the viewer: DocumentViewer
// knows nothing of dialogs, and is only given the X for the end of its header. The Dialog keeps focus inside, stops
// the app behind from scrolling or responding, and returns focus to the document card afterwards.
import { documentFileUrl, type Document } from '@yada/core'
import { useState } from 'react'

import { DocumentViewer } from '@/components/domain/DocumentViewer/DocumentViewer'
import { Dialog, DialogCloseButton, DialogContent, DialogTitle } from '@/components/ui/dialog'

interface Props {
  document: Document
  onClose: () => void
}

export function ViewerPreview({ document, onClose }: Props) {
  // What had focus when the preview opened (the document card): focus returns there when it closes. Radix returns it
  // only to a Dialog trigger, and this preview is opened by the page, not by a trigger.
  const [opener] = useState(() => globalThis.document.activeElement as HTMLElement | null)
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        showCloseButton={false}
        aria-describedby={undefined}
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          opener?.focus()
        }}
        // Inset from every edge of the viewport (more where there is room), as wide as a document needs at most.
        className="top-4 right-4 bottom-4 left-4 mx-auto flex w-auto max-w-5xl translate-x-0 translate-y-0 flex-col gap-0 overflow-hidden p-0 sm:top-10 sm:right-10 sm:bottom-10 sm:left-10"
      >
        <DialogTitle className="sr-only">{document.name}</DialogTitle>
        <DocumentViewer
          source={documentFileUrl(document.id)}
          format={document.file_type}
          name={document.name}
          headerAction={<DialogCloseButton />}
        />
      </DialogContent>
    </Dialog>
  )
}
