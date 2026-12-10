// The models to choose from and the ones chosen (product decision of 2026-12-05): the catalogue, read with each
// model's availability (a lightweight check the API makes as it is read: read again each time it is needed, never
// polled), the investigator and curator remembered, and remembering a choice as soon as it is made.
import { getModelPreferences, listModels, setModelPreferences, type ModelRole } from '@yada/core'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { client } from '@/client'
import { invalidate } from '@/data/invalidation'
import { queryKeys } from '@/data/queryKeys'

/** The models to choose from, in the API's order (alphabetical by display name), each with its availability. */
export function useModels() {
  return useQuery({ queryKey: queryKeys.models.list, queryFn: () => listModels(client), staleTime: 0 })
}

/** The investigator and the curator selected: those last chosen, or the first of each list. */
export function useModelPreferences() {
  return useQuery({ queryKey: queryKeys.models.preferences, queryFn: () => getModelPreferences(client) })
}

/** Remember a model chosen for a role, at once (the other role kept). */
export function useChooseModel() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ role, id }: { role: ModelRole; id: string }) => setModelPreferences(client, { [role]: id }),
    onSuccess: (preferences) => invalidate.modelsChosen(queryClient, preferences),
  })
}
