// Sessions (`/api/v1/sessions`): creating, listing, reading, renaming and deleting them; reading a conversation and
// following it from a cursor; reading one turn's analysis in detail; asking, resuming and stopping an investigation
// (ADR 0013). The rules are the API's: these only call it.
import type { ModelSelection, ModelSubstitution } from '../domain/models.ts'
import type { Conversation, Session, SessionProgress, TurnDetails } from '../domain/sessions.ts'
import type { PaginatedResponse, PaginationParams } from '../pagination.ts'
import { apiError, type YadaClient } from './client.ts'

const path = (id: string) => ({ params: { path: { session_id: id } } })

/** A page of the sessions, most recently active first, each with its latest investigation, and how many there are. */
export async function listSessions(
  client: YadaClient,
  page: PaginationParams = {},
): Promise<PaginatedResponse<Session>> {
  const { data, error, response } = await client.GET('/api/v1/sessions', { params: { query: page } })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** A new session investigating collection `collectionId`, titled `Session N`. Fails with 404 when the collection does
 * not exist, and 409 when it has no documents. */
export async function createSession(client: YadaClient, collectionId: string): Promise<Session> {
  const { data, error, response } = await client.POST('/api/v1/sessions', { body: { collection_id: collectionId } })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Session `id`. Fails with 404 when it does not exist. */
export async function getSession(client: YadaClient, id: string): Promise<Session> {
  const { data, error, response } = await client.GET('/api/v1/sessions/{session_id}', path(id))
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Give session `id` the title `title`, which is never replaced automatically. Fails with the API's reason, e.g. a
 * title too short or too long (422), or 404. */
export async function renameSession(client: YadaClient, id: string, title: string): Promise<Session> {
  const { data, error, response } = await client.PATCH('/api/v1/sessions/{session_id}', {
    ...path(id),
    body: { title },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Delete session `id` and its history, never its collection or documents. Fails with 409 while it is being
 * investigated, and 404. */
export async function deleteSession(client: YadaClient, id: string): Promise<void> {
  const { error, response } = await client.DELETE('/api/v1/sessions/{session_id}', path(id))
  if (!response.ok) throw apiError(response, error)
}

/** Session `id`'s conversation, and the cursor to follow it from. Fails with 409 for a session recorded by an earlier
 * version of YADA (its history is kept), and 404. */
export async function getConversation(client: YadaClient, id: string): Promise<Conversation> {
  const { data, error, response } = await client.GET('/api/v1/sessions/{session_id}/conversation', path(id))
  if (data === undefined) throw apiError(response, error)
  return data
}

/** What session `id`'s log recorded from `cursor` on, each update once, the latest investigation, and the cursor to
 * ask from next. Fails with 422 for a cursor outside the log, 409 as the conversation does, and 404. */
export async function getProgress(client: YadaClient, id: string, cursor: number): Promise<SessionProgress> {
  const { data, error, response } = await client.GET('/api/v1/sessions/{session_id}/progress', {
    params: { path: { session_id: id }, query: { cursor } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Turn `number` of session `id` in detail: its timing, models, activity, what was presented and its sources, derived
 * on request. Fails with 404 when the session or the turn does not exist, and 409 as the conversation does. */
export async function getTurnDetails(client: YadaClient, id: string, number: number): Promise<TurnDetails> {
  const { data, error, response } = await client.GET('/api/v1/sessions/{session_id}/turns/{number}/details', {
    params: { path: { session_id: id, number } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Ask session `id` `question`, queued as its next turn, with the models `selection` names; the session, with the
 * question as its investigation. Fails with the API's reason: a blank question or a selection that cannot be used
 * (422), a session being investigated or with an unfinished turn (409), or, without a selection, a model configuration
 * with a known error (503). */
export async function askQuestion(
  client: YadaClient,
  id: string,
  question: string,
  selection?: ModelSelection,
): Promise<Session> {
  const { data, error, response } = await client.POST('/api/v1/sessions/{session_id}/turns', {
    ...path(id),
    body: { question, ...selection },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Resume session `id`: its unfinished turn continues with the models it last ran with, or a question that never
 * began is asked again with its own; `substitution` replaces either model, or both. Fails with 409 when there is
 * nothing to resume, with 422 for a substitution that cannot be used, and as `askQuestion` does. */
export async function resumeSession(
  client: YadaClient,
  id: string,
  substitution?: ModelSubstitution,
): Promise<Session> {
  const { data, error, response } = await client.POST('/api/v1/sessions/{session_id}/resume', {
    ...path(id),
    ...(substitution ? { body: substitution } : {}),
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Stop session `id`'s investigation: a queued one is cancelled, a running one stops at its next step. Fails with 409
 * when nothing is queued or running. */
export async function stopSession(client: YadaClient, id: string): Promise<Session> {
  const { data, error, response } = await client.POST('/api/v1/sessions/{session_id}/stop', path(id))
  if (data === undefined) throw apiError(response, error)
  return data
}
