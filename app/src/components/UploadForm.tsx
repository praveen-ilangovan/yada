import { isSupportedFile, SUPPORTED_EXTENSIONS } from '@yada/core'
import { useRef, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'

interface Props {
  onUpload: (file: File) => Promise<void>
}

export function UploadForm({ onUpload }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!file) return
    if (!isSupportedFile(file.name)) {
      setError(`Choose a PDF, DOCX or Markdown file (${SUPPORTED_EXTENSIONS.join(', ')}).`)
      return
    }
    setBusy(true)
    setError(null)
    try {
      await onUpload(file)
      setFile(null)
      if (input.current) input.current.value = ''
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="flex flex-wrap items-center gap-x-4 gap-y-2" onSubmit={submit}>
      <label>
        Document{' '}
        <input
          ref={input}
          type="file"
          className="file:mr-2 file:rounded-md file:border file:border-input file:px-3 file:py-1"
          accept={SUPPORTED_EXTENSIONS.join(',')}
          onChange={(event) => {
            setFile(event.target.files?.[0] ?? null)
            setError(null)
          }}
        />
      </label>
      <Button type="submit" disabled={!file || busy}>
        {busy ? 'Uploading…' : 'Upload'}
      </Button>
      {error && (
        <p role="alert" className="my-2">
          {error}
        </p>
      )}
    </form>
  )
}
