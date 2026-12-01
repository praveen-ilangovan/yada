// Uploading one document: it is stored, its document created and its ingestion queued (POST /api/v1/documents).
import { uploadDocument, type Document } from '@yada/core'
import { useCallback } from 'react'
import { client } from '../client.ts'

/** A function that uploads a file and returns the document created for it. */
export function useDocumentUpload(): (file: File) => Promise<Document> {
  return useCallback((file: File) => uploadDocument(client, file), [])
}
