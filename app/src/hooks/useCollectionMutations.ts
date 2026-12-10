// What can be done to collections and their memberships: one mutation per action, each calling @yada/core and then
// its invalidation policy (data/invalidation.ts). Membership rules are the API's (only ready documents can join).
import {
  addDocumentsToCollection,
  createCollection,
  deleteCollection,
  removeDocumentFromCollection,
  renameCollection,
} from '@yada/core'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { client } from '@/client'
import { invalidate } from '@/data/invalidation'

/** Create an empty collection named `name`. */
export function useCreateCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (name: string) => createCollection(client, name),
    onSuccess: () => invalidate.collectionCreated(queryClient),
  })
}

/** Rename a collection. */
export function useRenameCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, name }: { id: string; name: string }) => renameCollection(client, id, name),
    onSuccess: (_collection, { id }) => invalidate.collectionRenamed(queryClient, id),
  })
}

/** Delete a collection; its documents are kept. Refused while sessions belong to it (the API's reason). */
export function useDeleteCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => deleteCollection(client, id),
    onSuccess: (_result, id) => invalidate.collectionDeleted(queryClient, id),
  })
}

/** A document and a collection, for the membership mutations. */
export interface Membership {
  collectionId: string
  documentId: string
}

/** Add a document to a collection. Resolves `true` if it was added, `false` if it was already in it. */
export function useAddToCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ collectionId, documentId }: Membership) =>
      (await addDocumentsToCollection(client, collectionId, [documentId])).includes(documentId),
    onSuccess: (_added, { collectionId }) => invalidate.membershipChanged(queryClient, collectionId),
  })
}

/** Take a document out of a collection; the document itself is kept. */
export function useRemoveFromCollection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ collectionId, documentId }: Membership) =>
      removeDocumentFromCollection(client, collectionId, documentId),
    onSuccess: (_result, { collectionId }) => invalidate.membershipChanged(queryClient, collectionId),
  })
}
