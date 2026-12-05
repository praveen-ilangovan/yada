// What can be done to sessions: one mutation per action, each calling @yada/core and then its invalidation policy
// (data/invalidation.ts). The rules are the API's (ADR 0013); an action it refuses fails with its reason.
import {
  askQuestion,
  createSession,
  deleteSession,
  renameSession,
  resumeSession,
  stopSession,
  type ModelSelection,
  type ModelSubstitution,
} from '@yada/core'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { client } from '@/client'
import { invalidate } from '@/data/invalidation'

/** Create a session investigating a collection (one with documents). */
export function useCreateSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (collectionId: string) => createSession(client, collectionId),
    onSuccess: () => invalidate.sessionCreated(queryClient),
  })
}

/** Give a session a person's title. */
export function useRenameSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) => renameSession(client, id, title),
    onSuccess: (session) => invalidate.sessionUpdated(queryClient, session),
  })
}

/** Delete a session and its history (refused while it is being investigated). */
export function useDeleteSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => deleteSession(client, id),
    onSuccess: (_result, id) => invalidate.sessionDeleted(queryClient, id),
  })
}

/** Ask a session a question, with the models selected: queued as its next turn, then followed. */
export function useAskQuestion() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, question, selection }: { id: string; question: string; selection: ModelSelection }) =>
      askQuestion(client, id, question, selection),
    onSuccess: (session) => invalidate.sessionUpdated(queryClient, session),
  })
}

/** Resume a session: its unfinished turn, or a question that never began, with either model substituted. */
export function useResumeSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, substitution }: { id: string; substitution?: ModelSubstitution }) =>
      resumeSession(client, id, substitution),
    onSuccess: (session) => invalidate.sessionUpdated(queryClient, session),
  })
}

/** Stop a session's investigation: a queued one is cancelled, a running one stops at its next step. */
export function useStopSession() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => stopSession(client, id),
    onSuccess: (session) => invalidate.sessionUpdated(queryClient, session),
  })
}
