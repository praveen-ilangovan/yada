import { canDelete, canRetry, describeProcessing, progressFraction, type Document } from '@yada/core'
import { useState } from 'react'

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
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <table className="documents">
        <thead>
          <tr>
            <th scope="col">Document</th>
            <th scope="col">Type</th>
            <th scope="col">Added</th>
            <th scope="col">Status</th>
            <th scope="col">
              <span className="visually-hidden">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {documents.map((document) => {
            const progress = document.processing.progress
            const fraction = progress ? progressFraction(progress) : null
            return (
              <tr key={document.id}>
                <td>{document.name}</td>
                <td>{document.file_type}</td>
                <td>{new Date(document.created_at).toLocaleString()}</td>
                <td>
                  <span data-status={document.processing.status}>{describeProcessing(document.processing)}</span>
                  {document.processing.status === 'running' && (
                    <progress max={1} value={fraction ?? undefined} aria-label={`${document.name} progress`} />
                  )}
                </td>
                <td className="actions">
                  {canRetry(document) && (
                    <button type="button" onClick={() => act(() => onRetry(document.id))}>
                      Retry
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={!canDelete(document)}
                    title={canDelete(document) ? undefined : 'Wait until its ingestion has finished'}
                    onClick={() => {
                      if (window.confirm(`Delete ${document.name}?`)) void act(() => onDelete(document.id))
                    }}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </>
  )
}
