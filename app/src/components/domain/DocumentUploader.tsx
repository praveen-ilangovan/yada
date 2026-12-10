// Choosing a document and uploading it, with the upload's immediate feedback. Reusable wherever documents are
// added: it has no heading, lists nothing and does not follow ingestion. The upload itself is `onUpload`'s.
import { errorMessage, isSupportedFile, SUPPORTED_EXTENSIONS } from '@yada/core'
import { Upload, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { ActionField, ActionFieldStatus, FieldFeedback, type Feedback } from '@/components/ui/action-field'
import { Button } from '@/components/ui/button'

const UPLOADED = 'Document uploaded successfully. It will be ready for analysis once processing is complete.'
const UNSUPPORTED = `Choose a PDF, DOCX or Markdown file (${SUPPORTED_EXTENSIONS.join(', ')}).`

interface Props {
  /** Uploads the file; resolves once its document is created, rejects with the reason it was not. */
  onUpload: (file: File) => Promise<unknown>
  /** Called once the document is created, in place of confirming it here: e.g. to close the panel the uploader is in. */
  onUploaded?: () => void
}

export function DocumentUploader({ onUpload, onUploaded }: Props) {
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
      await onUpload(file)
      clear()
      if (onUploaded) return onUploaded()
      refocus.current = 'select'
      setFeedback({ kind: 'success', message: UPLOADED })
    } catch (failure) {
      // The file stays selected, so Upload can be tried again.
      refocus.current = 'upload'
      setFeedback({ kind: 'error', message: errorMessage(failure) })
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
      <ActionField
        busy={uploading}
        actions={
          file !== null &&
          (uploading ? (
            <ActionFieldStatus>Uploading…</ActionFieldStatus>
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
          ))
        }
      >
        {file === null ? (
          <button
            ref={select}
            type="button"
            onClick={() => input.current?.click()}
            className="min-h-9 flex-1 rounded-md pl-3 text-left text-muted-foreground outline-none"
          >
            Choose a file from your computer…
          </button>
        ) : (
          <span className="min-w-0 flex-1 pl-3 type-field wrap-anywhere">
            <span className="type-identifier">{file.name}</span>
          </span>
        )}
      </ActionField>
      {feedback && <FieldFeedback feedback={feedback} />}
    </div>
  )
}
