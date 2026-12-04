// The shared document preview (hosted once by PreviewHost, opened with usePreview()): DocumentViewer in a floating
// panel over the blurred app, like macOS Quick Look. A lightweight preview, not a document reader. The panel, the
// backdrop and closing (the X, a click outside, Escape) belong here, not to the viewer: DocumentViewer knows nothing of
// dialogs, and is only given the X for the end of its header. The Dialog keeps focus inside, stops the app behind from
// scrolling or responding (the view behind is kept as it was, scroll position included), and returns focus to what
// opened it afterwards: a document card, a cited source. Over the analysis panel, it is the top layer: Escape and a
// click on its backdrop close it alone.
//
// Opened on a document, it shows the document. Opened on a source (the evidence viewer), it reads the source's
// document, then shows it with the source's place in it: its caption ([S6] · p. 642 · Chapter XII) under the name, and
// the renderer taken to it.
import { documentFileUrl, errorMessage, getDocument, type Document, type Source } from '@yada/core'
import { useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'

import { client } from '@/client'
import { sourceCaption } from '@/components/domain/analysisFormat'
import { DocumentViewer, type ViewerFocus } from '@/components/domain/DocumentViewer/DocumentViewer'
import { ViewerError, ViewerLoading } from '@/components/domain/DocumentViewer/ViewerStatus'
import { Dialog, DialogCloseButton, DialogContent, DialogTitle } from '@/components/ui/dialog'
import { queryKeys } from '@/data/queryKeys'

export function ViewerPreview({ document, onClose }: { document: Document; onClose: () => void }) {
  return (
    <PreviewFrame title={document.name} onClose={onClose}>
      <Viewed document={document} />
    </PreviewFrame>
  )
}

/** The evidence viewer: source `source`'s document, at the source. */
export function EvidencePreview({ source, onClose }: { source: Source; onClose: () => void }) {
  const documentId = source.document_id ?? ''
  const { data: document, error } = useQuery({
    queryKey: queryKeys.documents.one(documentId),
    queryFn: () => getDocument(client, documentId),
  })
  const focus: ViewerFocus = { caption: sourceCaption(source), pages: source.pages, blockIds: source.block_ids }
  const name = document?.name ?? source.document_name ?? source.key
  return (
    <PreviewFrame title={name} onClose={onClose}>
      {document ? (
        <Viewed document={document} focus={focus} />
      ) : (
        <div className="flex items-start gap-2 border-b border-border py-2 pr-2 pl-4">
          <div className="min-w-0 flex-1">{error ? <ViewerError message={errorMessage(error)} /> : <ViewerLoading />}</div>
          <DialogCloseButton />
        </div>
      )}
    </PreviewFrame>
  )
}

function Viewed({ document, focus }: { document: Document; focus?: ViewerFocus }) {
  return (
    <DocumentViewer
      source={documentFileUrl(document.id)}
      format={document.file_type}
      name={document.name}
      focus={focus}
      headerAction={<DialogCloseButton />}
    />
  )
}

function PreviewFrame({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  // What had focus when the preview opened: focus returns there when it closes. Radix returns it only to a Dialog
  // trigger, and this preview is opened by the page, not by a trigger.
  const [opener] = useState(() => globalThis.document.activeElement as HTMLElement | null)
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        showCloseButton={false}
        aria-describedby={undefined}
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          opener?.focus({ preventScroll: true })
        }}
        // Inset from every edge of the viewport (more where there is room), as wide as a document needs at most.
        className="top-4 right-4 bottom-4 left-4 mx-auto flex w-auto max-w-5xl translate-x-0 translate-y-0 flex-col gap-0 overflow-hidden p-0 sm:top-10 sm:right-10 sm:bottom-10 sm:left-10"
      >
        <DialogTitle className="sr-only">{title}</DialogTitle>
        {children}
      </DialogContent>
    </Dialog>
  )
}
