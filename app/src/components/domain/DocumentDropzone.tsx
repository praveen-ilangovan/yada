// Adding documents by dropping them, or browsing for them: a generous target, in the empty library (where adding the
// first documents is the one thing to do) and in the Library's Add document panel alike. The whole area is one control: clicking it, or Enter or Space on it, opens
// the file picker; files dropped on it are taken too. Each file dropped or chosen is uploaded at once (several, one after
// another): there is nothing to confirm. A file of a format YADA does not read is refused, saying which it reads; the
// others still go. Once every file is added, `onUploaded` is called (e.g. to close the panel it is in); if any was not,
// it says which and why, and stays. The upload itself is `onUpload`'s; it lists nothing and does not follow ingestion.
import { errorMessage, isSupportedFile, SUPPORTED_EXTENSIONS, SUPPORTED_FORMAT_NAMES } from '@yada/core'
import { Upload } from 'lucide-react'
import { Fragment, useRef, useState, type DragEvent } from 'react'

import { FieldFeedback, type Feedback } from '@/components/ui/action-field'
import { ProgressRing } from '@/components/ui/progress-ring'
import { cn } from 'cn'

interface Props {
  /** Uploads one file; resolves once its document is created, rejects with the reason it was not. */
  onUpload: (file: File) => Promise<unknown>
  /** Called once every file dropped or chosen was added: e.g. to close the panel the drop zone is in. */
  onUploaded?: () => void
}

export function DocumentDropzone({ onUpload, onUploaded }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [feedback, setFeedback] = useState<Feedback | null>(null)

  const upload = async (files: File[]) => {
    if (files.length === 0 || uploading) return
    const refused = files.filter((file) => !isSupportedFile(file.name))
    setFeedback(null)
    setUploading(true)
    const problems: Problem[] = refused.map((file) => ({
      name: file.name,
      reason: `choose a PDF, DOCX or Markdown file (${SUPPORTED_EXTENSIONS.join(', ')}).`,
    }))
    for (const file of files.filter((candidate) => isSupportedFile(candidate.name))) {
      try {
        await onUpload(file)
      } catch (failure) {
        problems.push({ name: file.name, reason: errorMessage(failure) })
      }
    }
    setUploading(false)
    if (input.current) input.current.value = ''
    if (problems.length > 0) setFeedback({ kind: 'error', message: <Problems problems={problems} /> })
    else onUploaded?.()
  }

  const dropped = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setOver(false)
    void upload([...event.dataTransfer.files])
  }

  return (
    <div className="flex w-full flex-col gap-3">
      <input
        ref={input}
        type="file"
        hidden
        multiple
        accept={SUPPORTED_EXTENSIONS.join(',')}
        onChange={(event) => void upload([...(event.target.files ?? [])])}
      />
      <div
        role="button"
        tabIndex={uploading ? -1 : 0}
        aria-disabled={uploading || undefined}
        onClick={() => !uploading && input.current?.click()}
        onKeyDown={(event) => {
          if (uploading || (event.key !== 'Enter' && event.key !== ' ')) return
          event.preventDefault()
          input.current?.click()
        }}
        onDragOver={(event) => {
          event.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={dropped}
        aria-busy={uploading}
        className={cn(
          'flex cursor-pointer flex-col items-center gap-3 rounded-2xl border border-dashed border-border px-6 py-12',
          'bg-card/20 transition-colors outline-none hover:bg-card/35',
          'focus-visible:border-ring focus-visible:bg-card/35 focus-visible:ring-2 focus-visible:ring-ring/40',
          over && 'border-primary bg-card/45',
          uploading && 'cursor-progress',
        )}
      >
        {uploading ? (
          <ProgressRing value={null} label="Uploading" className="size-8" />
        ) : (
          <Upload aria-hidden className="size-8 text-muted-foreground" strokeWidth={1.5} />
        )}
        <div className="flex flex-col items-center gap-1">
          <p className="type-lead">{uploading ? 'Uploading…' : 'Drop your documents here'}</p>
          <p className="type-ui text-muted-foreground">
            or <span className="text-primary">browse files</span>
          </p>
        </div>
        <p className="type-meta text-muted-foreground">{SUPPORTED_FORMAT_NAMES.join(' · ')}</p>
      </div>
      {feedback && <FieldFeedback feedback={feedback} />}
    </div>
  )
}

/** A file that was not added, and why. */
interface Problem {
  name: string
  reason: string
}

/** Each file that was not added, by name (an identifier), and why: one after another. */
function Problems({ problems }: { problems: Problem[] }) {
  return problems.map(({ name, reason }, index) => (
    <Fragment key={index}>
      {index > 0 && ' '}
      <span className="type-identifier">{name}</span>: {reason}
    </Fragment>
  ))
}
