// A turn's analysis at a glance, as its log substantiates it: how it ended (and why, when it did not answer); when it
// started and was last active, and the wall-clock time between, which includes any time it waited between runs; its
// pauses; each model that served it, by role (an analysing model's calls, a curator's curations: never called model
// calls, since one curation may make several), with tokens as their providers reported them; its tool calls; and how
// many documents had content presented and how many are cited. Given the details; it fetches nothing.
import type { ModelUse, TurnDetails } from '@yada/core'
import type { ReactNode } from 'react'

import { count, counted, dateTime, duration } from '@/components/domain/analysisFormat'

interface Props {
  details: TurnDetails
}

/** How the turn ended, in a word. */
function outcome(details: TurnDetails): string {
  if (details.state === 'finished') return 'Answered'
  if (details.state === 'interrupted') return 'Interrupted'
  return details.outcome === 'stopped' ? 'Stopped' : 'Paused'
}

export function AnalysisOverview({ details }: Props) {
  const cited = new Set(details.sources.filter((source) => source.available).map((source) => source.document_id)).size
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-3 type-ui type-numeric">
      <Item term="Outcome">
        <p>{outcome(details)}</p>
        {details.state !== 'finished' && details.reason && <p className="text-muted-foreground">{details.reason}</p>}
      </Item>
      <Item term="Started">{dateTime(details.started_at)}</Item>
      <Item term="Last activity">{dateTime(details.last_activity_at)}</Item>
      <Item term="Elapsed">
        <p>{duration(details.elapsed_seconds)}</p>
        <p className="text-muted-foreground">From its first recorded step to its last, including any time it waited.</p>
      </Item>
      <Item term="Pauses">
        {details.pauses.length === 0 ? (
          'None'
        ) : (
          <ul className="flex flex-col gap-1">
            {details.pauses.map((pause) => (
              <li key={pause.position}>
                {pause.reason} <span className="text-muted-foreground">({dateTime(pause.at)})</span>
              </li>
            ))}
          </ul>
        )}
      </Item>
      <Item term="Models">
        {details.models.length === 0 ? (
          'None recorded'
        ) : (
          <ul className="flex flex-col gap-3">
            {details.models.map((model) => (
              <li key={`${model.role}/${model.provider}/${model.name}/${model.revision}`}>
                <ModelLine model={model} />
              </li>
            ))}
          </ul>
        )}
        {details.unusable_responses > 0 && (
          <p className="mt-2 text-muted-foreground">
            {counted(details.unusable_responses, 'response')} could not be used; their model and tokens are not
            recorded.
          </p>
        )}
      </Item>
      <Item term="Tool calls">
        {count(details.tool_calls)}
        {details.failed_tool_calls > 0 && `, ${count(details.failed_tool_calls)} failed`}
      </Item>
      <Item term="Documents">
        {count(details.presented.length)} with content presented, {count(cited)} cited
      </Item>
    </dl>
  )
}

function Item({ term, children }: { term: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className="min-w-0 wrap-break-word">{children}</dd>
    </>
  )
}

/** A model, its role, what it did, and its tokens. */
function ModelLine({ model }: { model: ModelUse }) {
  const analysing = model.role === 'analysing'
  return (
    <>
      <p>
        <span className="type-identifier">
          {model.provider ? `${model.provider} · ` : ''}
          {model.name}
        </span>
        {model.revision && (
          <span className="text-muted-foreground">
            {' '}
            (revision <span className="type-identifier">{model.revision}</span>)
          </span>
        )}
      </p>
      <p className="text-muted-foreground">
        {analysing ? 'Analysing' : 'Curating the context'}:{' '}
        {analysing ? counted(model.count, 'model call') : counted(model.count, 'curation')}
      </p>
      {!analysing && (
        <p className="text-muted-foreground">A curation can make several model calls; they are not counted apart.</p>
      )}
      <p className="text-muted-foreground">{tokens(model)}</p>
    </>
  )
}

/** A model's tokens as its provider reported them, each one not reported said so. */
function tokens(model: ModelUse): string {
  const all = [model.input_tokens, model.output_tokens, model.cached_input_tokens]
  if (all.every((value) => value === null)) return 'Tokens not reported'
  const one = (value: number | null) => (value === null ? 'not reported' : count(value))
  return `Tokens: ${one(model.input_tokens)} in, ${one(model.output_tokens)} out, ${one(model.cached_input_tokens)} cached in`
}
