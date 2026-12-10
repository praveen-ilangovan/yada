// The models a person chooses from and the ones they chose, as the API reports them (product decision of 2026-12-05):
// the backend's model profiles, each able to investigate, and some to curate. The API decides; these only read it.
import type { components } from '../types/api.generated.ts'
import { investigationState, unfinishedTurn, type Conversation } from './sessions.ts'

type Schemas = components['schemas']

export type Model = Schemas['ModelOut']
export type ModelAvailability = Schemas['AvailabilityOut']
export type ModelPreferences = Schemas['ModelPreferencesOut']

/** The models a turn is asked with: the investigator's and the curator's profiles, by ID. */
export interface ModelSelection {
  investigator: string
  curator: string
}

/** What to resume with instead of what the turn last ran with: either model, or both. */
export interface ModelSubstitution {
  investigator?: string
  curator?: string
}

/** The models that can curate, in the catalogue's order (alphabetical by display name). */
export function curators(models: readonly Model[]): Model[] {
  return models.filter((model) => model.curator !== null)
}

/** How each integration protocol a profile can configure is named where people see it: as the API YADA speaks to the
 * model with, never as who provides it (an Ollama API can be anyone's server; an OpenAI-compatible one, any service). */
const PROTOCOL_NAMES: Record<string, string> = {
  ollama: 'Ollama API',
  openai_responses: 'OpenAI Responses API',
  openai_compatible: 'OpenAI-compatible API',
}

/** The name of an integration protocol ("Ollama API"); one YADA does not know, as recorded. */
export function protocolName(protocol: string): string {
  return PROTOCOL_NAMES[protocol] ?? protocol
}

/**
 * What a model is said to be served by: the provider its profile names (`provider_name`), when configured, as who
 * provides it (`kind: 'provider'`); otherwise only the protocol YADA speaks to it with (`kind: 'protocol'`, named as
 * an API), never presented as who provides it; nothing when neither is recorded. Never read from the model's name or
 * its endpoint (ADR 0013, amended 2026-12-10).
 */
export function servedBy(
  protocol: string | null,
  configured: string | null | undefined,
): { name: string; kind: 'provider' | 'protocol' } | null {
  if (configured) return { name: configured, kind: 'provider' }
  return protocol !== null ? { name: protocolName(protocol), kind: 'protocol' } : null
}

/** The two roles a person chooses a model for. */
export type ModelRole = 'investigator' | 'curator'

/** A model a resume keeps unless substituted: its profile (`null` when it is not one a person can choose, e.g. a
 * curator configured by the server's settings) and how it is shown. */
export interface KeptModel {
  profile: string | null
  label: string
}

export type KeptModels = Record<ModelRole, KeptModel>

/** A choice of model per role as shown: a profile, or `null` for the kept model that is not a profile. */
export type ShownModels = Record<ModelRole, string | null>

/** What resuming `conversation` uses unless a person substitutes either model: an unfinished turn's last recorded
 * models, or the models a question that never started was asked with. `null` when it keeps none (the turn ran before
 * configurations were recorded, or the question was asked without a selection: both must be chosen), or when there
 * is nothing to resume. */
export function keptModels(conversation: Conversation): KeptModels | null {
  if (investigationState(conversation.session, conversation.turns) !== 'resumable') return null
  if (unfinishedTurn(conversation.turns)) {
    const recorded = conversation.resume_models
    if (!recorded) return null
    return {
      investigator: { profile: recorded.investigator.profile, label: recorded.investigator.display_name },
      curator: { profile: recorded.curator.profile, label: recorded.curator.display_name },
    }
  }
  const asked = conversation.session.investigation
  if (!asked?.investigator || !asked.curator) return null
  return {
    investigator: { profile: asked.investigator, label: asked.investigator },
    curator: { profile: asked.curator, label: asked.curator },
  }
}

/** The models shown for each role: one a person just chose, otherwise the one a resume keeps, otherwise the one
 * remembered. */
export function shownModels(
  kept: KeptModels | null,
  remembered: ModelPreferences | undefined,
  chosen: Partial<Record<ModelRole, string>>,
): ShownModels {
  const shown = (role: ModelRole) => chosen[role] ?? (kept ? kept[role].profile : (remembered?.[role] ?? null))
  return { investigator: shown('investigator'), curator: shown('curator') }
}

/** The models a question is asked with: those shown, a kept model that is not a profile replaced by the one
 * remembered. `null` when a role has none (there are no models to choose). */
export function askSelection(shown: ShownModels, remembered: ModelPreferences | undefined): ModelSelection | null {
  const investigator = shown.investigator ?? remembered?.investigator ?? null
  const curator = shown.curator ?? remembered?.curator ?? null
  return investigator && curator ? { investigator, curator } : null
}

/** What a resume sends: with models kept, only those a person substituted (none: the kept ones, by default);
 * without, both shown, since both must be chosen. `null` when a role has none to send. */
export function resumeSubstitution(
  kept: KeptModels | null,
  shown: ShownModels,
  chosen: Partial<Record<ModelRole, string>>,
): ModelSubstitution | null {
  if (kept) return { ...chosen }
  return shown.investigator && shown.curator ? { investigator: shown.investigator, curator: shown.curator } : null
}
