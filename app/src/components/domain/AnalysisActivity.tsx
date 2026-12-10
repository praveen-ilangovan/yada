// What a turn's analysis did, step by step, in the order recorded: a timeline, each step its action in a few words with
// an icon, what it was given (a search's query, a page), what it acted on (a document; a section, by its most specific
// heading, with its document) and what came of it (new passages, content newly presented, a failure), each only as the
// API's structured facts record it (stepParts in @yada/core); a target that cannot be named says why. A step the API
// gives no facts for (a tool this version does not describe) is its words. A curation's sizes beneath it. Steps whose times read the same share one time above them, still in their recorded
// order: one after another, never at once. The date shows the first time and whenever the day changes. Given the
// steps; it fetches nothing.
import { stepParts, type AnalysisStep, type StepAction, type TargetParts } from '@yada/core'
import {
  BookOpen,
  CircleX,
  Cpu,
  Eye,
  Footprints,
  List,
  ListChecks,
  NotebookPen,
  Pause,
  RotateCcw,
  Search,
  Shrink,
  Wrench,
  type LucideIcon,
} from 'lucide-react'

import { count, counted, timeSince } from '@/components/domain/analysisFormat'

interface Props {
  steps: AnalysisStep[]
}

const ICON: Record<StepAction, LucideIcon> = {
  search: Search,
  list: List,
  look: Eye,
  read: BookOpen,
  navigate: Footprints,
  note: NotebookPen,
  check: ListChecks,
  tool: Wrench,
  condense: Shrink,
  retry: RotateCcw,
  pause: Pause,
  model: Cpu,
}

export function AnalysisActivity({ steps }: Props) {
  if (steps.length === 0) return <p className="type-ui text-muted-foreground">No steps were recorded.</p>
  // Steps recorded within the same second share its time (to the second, as it is shown).
  const groups: { second: string; time: string; at: string; steps: AnalysisStep[] }[] = []
  for (const step of steps) {
    const second = new Date(step.at).toISOString().slice(0, 19)
    const last = groups.at(-1)
    if (last && last.second === second) last.steps.push(step)
    else groups.push({ second, time: timeSince(step.at, last?.at), at: step.at, steps: [step] })
  }
  return (
    <ol aria-label="Activity" className="flex flex-col gap-4 type-ui type-numeric">
      {groups.map((group) => (
        <li key={group.steps[0].position} className="flex flex-col gap-2">
          <time dateTime={group.at} className="type-meta text-muted-foreground">
            {group.time}
          </time>
          <ol className="flex flex-col gap-3">
            {group.steps.map((step) => (
              <Step key={`${step.kind}/${step.position}`} step={step} />
            ))}
          </ol>
        </li>
      ))}
    </ol>
  )
}

function Step({ step }: { step: AnalysisStep }) {
  const parts = stepParts(step)
  const Icon = ICON[parts.action]
  return (
    <li className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-2.5">
      <Icon aria-hidden className="mt-0.5 size-4 text-muted-foreground" />
      <div className="flex min-w-0 flex-col gap-0.5">
        <p className="type-ui-strong">
          {parts.label}
          {parts.identifier && (
            <>
              {' '}
              <span className="type-identifier">{parts.identifier}</span>
            </>
          )}
        </p>
        {parts.input && (
          <p className="wrap-anywhere">{'query' in parts.input ? `“${parts.input.query}”` : `Page ${parts.input.page}`}</p>
        )}
        {parts.targets.map((target, index) => (
          <Target key={index} target={target} />
        ))}
        {parts.result && (
          <p className="flex items-center gap-1.5 text-muted-foreground">
            {step.failed && <CircleX aria-hidden className="size-3.5 shrink-0" />}
            {parts.result}
          </p>
        )}
        {step.curation && <p className="type-meta text-muted-foreground">{curation(step.curation)}</p>}
      </div>
    </li>
  )
}

const UNNAMED: Record<NonNullable<TargetParts['unnamed']>, string> = {
  unresolved: 'Not a key of this session',
  unavailable: 'No longer stored',
  'heading unknown': 'Heading not known',
}

/** What a step acted on: a document by its filename; a section by its heading, then its document; or why not. */
function Target({ target }: { target: TargetParts }) {
  return (
    <>
      {target.name !== null ? (
        <p className={target.file ? 'type-technical wrap-anywhere' : 'wrap-anywhere'}>{target.name}</p>
      ) : (
        target.unnamed && <p className="text-muted-foreground">{UNNAMED[target.unnamed]}</p>
      )}
      {target.document && <p className="type-technical wrap-anywhere text-muted-foreground">{target.document.name}</p>}
    </>
  )
}

function curation(sizes: NonNullable<AnalysisStep['curation']>): string {
  const condensed = sizes.condensed === 0 ? 'kept as it was' : `condensed ${counted(sizes.condensed, 'time')}`
  return (
    `Drew on ${count(sizes.drawn_from)} of ${counted(sizes.available, 'earlier entry', 'earlier entries')}, ${condensed}: ` +
    `about ${count(sizes.history_tokens)} tokens, from about ${count(sizes.context_tokens)} needed before curating, ` +
    `with room for ${count(sizes.budget_tokens)}. Took ${sizes.seconds.toFixed(1)} s.`
  )
}
