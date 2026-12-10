// What an analysis is doing for the turn being analysed, in words (the API's: queries and the names of what it read,
// never its reasoning), inline and as it happens: a discreet heading that says how many steps there have been, with
// the list open below it (the steps appear as they complete), which the reader may close. Once the turn is no longer
// being analysed, its activity is in its analysis details instead. Given the activity; it fetches nothing.
import type { Activity } from '@yada/core'
import { ChevronRight } from 'lucide-react'

import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { ProgressRing } from '@/components/ui/progress-ring'

interface Props {
  activity: Activity[]
}

function stepsLabel(count: number): string {
  return `${count} ${count === 1 ? 'step' : 'steps'}`
}

export function ActivitySection({ activity }: Props) {
  return (
    <Collapsible defaultOpen>
      <div className="flex items-center gap-2 type-ui text-muted-foreground">
        <CollapsibleTrigger className="group flex items-center gap-1.5 rounded-sm focus-visible:outline-1 focus-visible:outline-offset-4">
          <ChevronRight
            aria-hidden
            className="size-4 transition-transform group-data-[state=open]:rotate-90 motion-reduce:transition-none"
          />
          <span>
            Analysing
            {activity.length > 0 && ` · ${stepsLabel(activity.length)}`}
          </span>
        </CollapsibleTrigger>
        <ProgressRing value={null} label="Analysing" className="size-4" />
      </div>
      <CollapsibleContent>
        {activity.length > 0 ? (
          <ol className="mt-3 flex flex-col gap-1.5 border-l border-border pl-4 type-ui text-muted-foreground type-numeric">
            {activity.map((step) => (
              <li key={step.position}>
                {step.text}
                {step.failed && <span className="sr-only"> (it failed)</span>}
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 pl-5.5 type-ui text-muted-foreground">Nothing yet.</p>
        )}
      </CollapsibleContent>
    </Collapsible>
  )
}
