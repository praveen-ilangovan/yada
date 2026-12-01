import { isSupportedFile, SUPPORTED_EXTENSIONS } from '@yada/core'
import { useRef, useState, type FormEvent } from 'react'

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
    <form className="upload" onSubmit={submit}>
      <label>
        Document{' '}
        <input
          ref={input}
          type="file"
          accept={SUPPORTED_EXTENSIONS.join(',')}
          onChange={(event) => {
            setFile(event.target.files?.[0] ?? null)
            setError(null)
          }}
        />
      </label>
      <button type="submit" disabled={!file || busy}>
        {busy ? 'Uploading…' : 'Upload'}
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </form>
  )
}
