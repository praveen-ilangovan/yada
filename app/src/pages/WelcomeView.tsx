// The empty library: a welcome and a way to add the first document, centred in the space below the navbar. It is
// given the upload (onUpload) and reuses DocumentUploader unchanged; it fetches nothing and decides nothing about
// when it is shown.
import { SUPPORTED_FORMAT_NAMES } from '@yada/core'

import { DocumentUploader } from '@/components/domain/DocumentUploader'

interface Props {
  /** Uploads the file; resolves once its document is created, rejects with the reason it was not. */
  onUpload: (file: File) => Promise<unknown>
}

export function WelcomeView({ onUpload }: Props) {
  return (
    <main className="flex flex-1 items-center justify-center px-4 py-16">
      <div className="w-full max-w-120">
        <div className="text-center">
          <h1 className="text-3xl font-semibold">Welcome to YADA</h1>
          <p className="mt-3 text-muted-foreground">Add your first document to get started.</p>
        </div>
        <div className="mt-10">
          <DocumentUploader onUpload={onUpload} />
        </div>
        <p className="mt-4 text-center text-sm text-muted-foreground">{SUPPORTED_FORMAT_NAMES.join(' · ')}</p>
      </div>
    </main>
  )
}
