// What an analysis is doing for the turn being analysed, in words (the API's: queries and the names of what it read,
// never its reasoning), inline and as it happens: a discreet heading that says how many steps there have been and how
// long this run has taken so far (counted up each second from when its job began, as recorded: a resume counts from
// its own start), with the list open below it (the steps appear as they complete), which the reader may close; the
// heading, its time and its ring stay in view when it is closed. Once the turn is no longer being analysed, its
// activity is in its analysis details instead. Given the activity and when the run began; it fetches nothing.
import type { Activity } from '@yada/core'
import { ChevronRight } from 'lucide-react'
import { useEffect, useState } from 'react'

import { clock } from '@/components/domain/analysisFormat'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { ProgressRing } from '@/components/ui/progress-ring'

interface Props {
  activity: Activity[]
  /** When this run began (ISO), as recorded; `null` while it is not known (nothing is counted then). */
  runStartedAt?: string | null
}

function stepsLabel(count: number): string {
  return `${count} ${count === 1 ? 'step' : 'steps'}`
}

/** Seconds since `since`, counted up each second; `null` without a `since`. */
function useElapsed(since: string | null): number | null {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (since === null) return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [since])
  return since === null ? null : (now - new Date(since).getTime()) / 1000
}

export function ActivitySection({ activity, runStartedAt = null }: Props) {
  const elapsed = useElapsed(runStartedAt)
  return (
    <Collapsible defaultOpen>
      <div className="flex items-center gap-2 type-ui text-muted-foreground">
        <CollapsibleTrigger className="group flex items-center gap-1.5 rounded-sm focus-visible:outline-1 focus-visible:outline-offset-4">
          <ChevronRight
            aria-hidden
            className="size-4 transition-transform group-data-[state=open]:rotate-90 motion-reduce:transition-none"
          />
          <span className="type-numeric">
            Analysing
            {activity.length > 0 && ` · ${stepsLabel(activity.length)}`}
            {elapsed !== null && (
              <>
                {' · '}
                <time aria-label={`${clock(elapsed)} so far in this run`}>{clock(elapsed)}</time>
              </>
            )}
          </span>
        </CollapsibleTrigger>
        <ProgressRing value={null} label="Analysing" className="size-4" />
      </div>
      <CollapsibleContent>
        {activity.length > 0 && (
          <ol className="mt-3 flex flex-col gap-1.5 border-l border-border pl-4 type-ui text-muted-foreground type-numeric">
            {activity.map((step) => (
              <li key={step.position}>
                {step.text}
                {step.failed && <span className="sr-only"> (it failed)</span>}
              </li>
            ))}
          </ol>
        )}
      </CollapsibleContent>
    </Collapsible>
  )
}
