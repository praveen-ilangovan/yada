import { canDelete, canRetry, describeProcessing, progressFraction, type Document } from '@yada/core'
import { useState } from 'react'

import { Button } from '@/components/ui/button'

const CELL = 'border-b border-border p-2 text-left align-top'

interface Props {
  documents: Document[]
  onRetry: (id: string) => Promise<void>
  onDelete: (id: string) => Promise<void>
}

export function DocumentList({ documents, onRetry, onDelete }: Props) {
  const [error, setError] = useState<string | null>(null)

  const act = async (action: () => Promise<void>) => {
    setError(null)
    try {
      await action()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure))
    }
  }

  if (documents.length === 0) return <p>No documents yet.</p>

  return (
    <>
      {error && (
        <p role="alert" className="my-2">
          {error}
        </p>
      )}
      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th scope="col" className={`${CELL} font-bold`}>Document</th>
            <th scope="col" className={`${CELL} font-bold`}>Type</th>
            <th scope="col" className={`${CELL} font-bold`}>Added</th>
            <th scope="col" className={`${CELL} font-bold`}>Status</th>
            <th scope="col" className={`${CELL} font-bold`}>
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {documents.map((document) => {
            const progress = document.processing.progress
            const fraction = progress ? progressFraction(progress) : null
            return (
              <tr key={document.id}>
                <td className={CELL}>{document.name}</td>
                <td className={CELL}>{document.file_type}</td>
                <td className={CELL}>{new Date(document.created_at).toLocaleString()}</td>
                <td className={CELL}>
                  <span data-status={document.processing.status}>{describeProcessing(document.processing)}</span>
                  {document.processing.status === 'running' && (
                    <progress className="mt-1 block w-full accent-foreground" max={1} value={fraction ?? undefined} aria-label={`${document.name} progress`} />
                  )}
                </td>
                <td className={`${CELL} space-x-2 whitespace-nowrap`}>
                  {canRetry(document) && (
                    <Button type="button" variant="outline" size="sm" onClick={() => act(() => onRetry(document.id))}>
                      Retry
                    </Button>
                  )}
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!canDelete(document)}
                    title={canDelete(document) ? undefined : 'Wait until its ingestion has finished'}
                    onClick={() => {
                      if (window.confirm(`Delete ${document.name}?`)) void act(() => onDelete(document.id))
                    }}
                  >
                    Delete
                  </Button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </>
  )
}
