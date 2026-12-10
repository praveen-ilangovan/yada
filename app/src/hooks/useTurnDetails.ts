// One turn's analysis in detail, read through the query cache when the analysis panel shows it (ADR 0013): fetched on
// demand, never followed. It is read as the turn was when the conversation last showed it (its state and how many
// steps it had), so a turn that changes since (resumed, say) is read again, and one that has not is not.
import { getTurnDetails, type Turn } from '@yada/core'
import { skipToken, useQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { queryKeys } from '@/data/queryKeys'

/** Turn `turn` of session `sessionId` in detail; nothing is read without a turn. */
export function useTurnDetails(sessionId: string, turn: Turn | undefined) {
  return useQuery({
    queryKey: queryKeys.sessions.turnDetails(sessionId, turn?.number ?? 0, turn ? revision(turn) : ''),
    queryFn: turn ? () => getTurnDetails(client, sessionId, turn.number) : skipToken,
    staleTime: Infinity, // the same revision of a turn has the same details: only a change to the turn reads it again
  })
}

function revision(turn: Turn): string {
  return `${turn.state}/${turn.outcome ?? ''}/${turn.activity.length}`
}
