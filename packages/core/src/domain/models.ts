// The models a person chooses from and the ones they chose, as the API reports them (product decision of 2026-12-05):
// the backend's model profiles, each able to investigate, and some to curate. The API decides; these only read it.
import type { components } from '../types/api.generated.ts'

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
