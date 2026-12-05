// Models (`/api/v1/models`, `/api/v1/preferences/models`): the model profiles to choose from, with their availability
// checked lightly as they are read, and the investigator and curator last chosen (product decision of 2026-12-05).
// The rules are the API's: these only call it.
import type { Model, ModelPreferences } from '../domain/models.ts'
import { apiError, type YadaClient } from './client.ts'

/** Every model profile, in alphabetical order of display name, each with its availability as investigator and, for one
 * that can curate, as curator. Availability informs a choice; it never prevents an attempt. */
export async function listModels(client: YadaClient): Promise<Model[]> {
  const { data, error, response } = await client.GET('/api/v1/models')
  if (data === undefined) throw apiError(response, error)
  return data
}

/** The investigator and the curator selected: those last chosen, or the first of each list. */
export async function getModelPreferences(client: YadaClient): Promise<ModelPreferences> {
  const { data, error, response } = await client.GET('/api/v1/preferences/models')
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Remember the investigator, the curator or both, as just chosen (the other kept). Fails with 422 for a profile that
 * is not a model to choose from, or a curator whose profile cannot curate. */
export async function setModelPreferences(
  client: YadaClient,
  chosen: { investigator?: string; curator?: string },
): Promise<ModelPreferences> {
  const { data, error, response } = await client.PUT('/api/v1/preferences/models', { body: chosen })
  if (data === undefined) throw apiError(response, error)
  return data
}
