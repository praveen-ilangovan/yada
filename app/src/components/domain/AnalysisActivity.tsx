// What a turn's analysis did, step by step, in order: each step's time (its date too, the first time and whenever the
// day changes), its words (the conversation's), whether it failed, what a search or listing newly returned, and a
// curation's sizes (estimated tokens). Pauses, curations that failed and changes of model are steps too. An identifier
// the words contain (a tool's name, a model's: given apart by the API) is set in the Technical typeface. Given the
// steps; it fetches nothing.
import type { AnalysisStep } from '@yada/core'

import { count, counted, timeSince } from '@/components/domain/analysisFormat'

interface Props {
  steps: AnalysisStep[]
}

export function AnalysisActivity({ steps }: Props) {
  if (steps.length === 0) return <p className="type-ui text-muted-foreground">No steps were recorded.</p>
  return (
    <ol className="flex flex-col gap-3 border-l border-border pl-4 type-ui type-numeric">
      {steps.map((step, index) => (
        <li key={`${step.kind}/${step.position}`} className="flex flex-col gap-0.5">
          <span className="text-muted-foreground type-numeric">
            <time dateTime={step.at}>{timeSince(step.at, steps[index - 1]?.at)}</time>
          </span>
          <span>
            <Words text={step.text} identifier={step.tool ?? step.model} />
            {step.failed && <span className="text-muted-foreground"> Failed.</span>}
          </span>
          {step.returned && <span className="text-muted-foreground">{returned(step.returned)}</span>}
          {step.curation && <span className="text-muted-foreground">{curation(step.curation)}</span>}
        </li>
      ))}
    </ol>
  )
}

function returned({ passages, documents }: NonNullable<AnalysisStep['returned']>): string {
  if (passages === 0) return 'Returned no passages not already returned in this analysis.'
  return `Returned ${counted(passages, 'new passage')} from ${counted(documents, 'document')}.`
}

function curation(sizes: NonNullable<AnalysisStep['curation']>): string {
  const condensed = sizes.condensed === 0 ? 'kept as it was' : `condensed ${counted(sizes.condensed, 'time')}`
  return (
    `Drew on ${count(sizes.drawn_from)} of ${counted(sizes.available, 'earlier entry', 'earlier entries')}, ${condensed}: ` +
    `about ${count(sizes.history_tokens)} tokens, from about ${count(sizes.context_tokens)} needed before curating, ` +
    `with room for ${count(sizes.budget_tokens)}. Took ${sizes.seconds.toFixed(1)} s.`
  )
}

/** The words, with the identifier they contain (its first occurrence) in the Technical typeface. */
function Words({ text, identifier }: { text: string; identifier: string | null }) {
  const at = identifier ? text.indexOf(identifier) : -1
  if (!identifier || at < 0) return text
  return (
    <>
      {text.slice(0, at)}
      <span className="type-identifier">{identifier}</span>
      {text.slice(at + identifier.length)}
    </>
  )
}
