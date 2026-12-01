// Choosing a document and uploading it, with the upload's immediate feedback. Reusable wherever documents are
// added: it has no heading, lists nothing and does not follow ingestion; `onUploaded` hands over the document created.
import { isSupportedFile, SUPPORTED_EXTENSIONS, type Document } from '@yada/core'
import { LoaderCircle, Upload, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui/button'
import { useDocumentUpload } from '@/hooks/useDocumentUpload'

const UPLOADED = 'Document uploaded successfully. It will be ready for analysis once processing is complete.'
const UNSUPPORTED = `Choose a PDF, DOCX or Markdown file (${SUPPORTED_EXTENSIONS.join(', ')}).`

type Feedback = { kind: 'success' | 'error'; message: string }

interface Props {
  /** Called with the document created for each successful upload. */
  onUploaded?: (document: Document) => void
}

export function DocumentUploader({ onUploaded }: Props) {
  const upload = useDocumentUpload()
  const input = useRef<HTMLInputElement>(null)
  const select = useRef<HTMLButtonElement>(null)
  const uploadButton = useRef<HTMLButtonElement>(null)
  // Where keyboard focus goes once the control it was on is replaced: the select button after Clear or a successful
  // upload, Upload after a failed one. Applied after the render that shows it.
  const refocus = useRef<'select' | 'upload' | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [feedback, setFeedback] = useState<Feedback | null>(null)

  const clear = () => {
    setFile(null)
    if (input.current) input.current.value = ''
  }

  const choose = (chosen: File | null) => {
    if (chosen === null) return // the picker was cancelled: keep what was there
    if (!isSupportedFile(chosen.name)) {
      clear()
      setFeedback({ kind: 'error', message: UNSUPPORTED })
      return
    }
    setFile(chosen)
    setFeedback(null)
  }

  const submit = async () => {
    if (!file) return
    setUploading(true)
    setFeedback(null)
    try {
      const document = await upload(file)
      clear()
      refocus.current = 'select'
      setFeedback({ kind: 'success', message: UPLOADED })
      onUploaded?.(document)
    } catch (failure) {
      // The file stays selected, so Upload can be tried again.
      refocus.current = 'upload'
      setFeedback({ kind: 'error', message: failure instanceof Error ? failure.message : String(failure) })
    } finally {
      setUploading(false)
    }
  }

  useEffect(() => {
    if (refocus.current === null || uploading) return
    const target = refocus.current === 'select' ? select.current : uploadButton.current
    target?.focus()
    refocus.current = null
  })

  return (
    <div className="w-full">
      <input
        ref={input}
        type="file"
        hidden
        accept={SUPPORTED_EXTENSIONS.join(',')}
        onChange={(event) => choose(event.target.files?.[0] ?? null)}
      />
      <div
        className="flex min-h-12 w-full items-center gap-2 rounded-xl border border-input bg-background p-1.5"
        aria-busy={uploading}
      >
        {file === null ? (
          <button
            ref={select}
            type="button"
            onClick={() => input.current?.click()}
            className="min-h-9 flex-1 rounded-md pl-3 text-left text-muted-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            Select a document…
          </button>
        ) : (
          <>
            <span className="min-w-0 flex-1 pl-3 wrap-anywhere">{file.name}</span>
            <div className="flex shrink-0 items-center gap-2">
              {uploading ? (
                <span role="status" className="flex h-9 items-center gap-2 px-4 text-sm font-medium">
                  <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />
                  Uploading…
                </span>
              ) : (
                <>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={`Clear ${file.name}`}
                    onClick={() => {
                      clear()
                      setFeedback(null)
                      refocus.current = 'select'
                    }}
                  >
                    <X aria-hidden />
                  </Button>
                  <Button ref={uploadButton} type="button" onClick={submit}>
                    <Upload aria-hidden />
                    Upload
                  </Button>
                </>
              )}
            </div>
          </>
        )}
      </div>
      {feedback && (
        <p role={feedback.kind === 'error' ? 'alert' : 'status'} className="mt-2">
          {feedback.message}
        </p>
      )}
    </div>
  )
}
