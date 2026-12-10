// A turn's analysis at a glance, as its log substantiates it. First four figures side by side (two by two where the
// panel is narrow): how it ended, the wall-clock time from its first recorded step to its last (which includes any
// time it waited between runs), its model calls (the analyser's; a curator's curations are counted apart, since one
// may make several calls) and its tool calls. Then why it ended, when it did not answer (in a few words, from the
// outcome recorded); when it started and was last active; its pauses, grouped by why, every time kept; how many documents had content presented and how many are cited; and each model that served
// it, by role, named as the composer names it, with its revision (a long hash shortened, copied whole on request) and
// its tokens as their providers reported them, each figure apart. Given the details; it fetches nothing.
import {
  analysisOutcome,
  modelCalls,
  pauseLabel,
  pausesByReason,
  shortRevision,
  type ModelUse,
  type TurnDetails,
} from '@yada/core'
import { Fragment, type ReactNode } from 'react'

import { ModelLabel } from '@/components/domain/ModelLabel'
import { count, counted, dateTime, duration, timeSince } from '@/components/domain/analysisFormat'
import { CopyButton } from '@/components/ui/copy-button'

interface Props {
  details: TurnDetails
}

export function AnalysisOverview({ details }: Props) {
  const cited = new Set(details.sources.filter((source) => source.available).map((source) => source.document_id)).size
  const curations = details.models.filter((model) => model.role === 'curating').reduce((sum, model) => sum + model.count, 0)
  return (
    <div className="flex flex-col gap-6 type-ui type-numeric">
      <div className="flex flex-col gap-2">
        <dl className="@container grid grid-cols-2 gap-2 @md:grid-cols-4">
          <Figure term="Outcome" value={analysisOutcome(details)} />
          <Figure term="Elapsed" value={duration(details.elapsed_seconds)} />
          <Figure
            term="Model calls"
            value={details.models.length === 0 ? '—' : count(modelCalls(details.models))}
            notes={[
              details.models.length === 0 && 'Not recorded',
              curations > 0 && counted(curations, 'curation'),
              details.unusable_responses > 0 && counted(details.unusable_responses, 'unusable response'),
            ]}
          />
          <Figure
            term="Tool calls"
            value={count(details.tool_calls)}
            notes={[details.failed_tool_calls > 0 && `${count(details.failed_tool_calls)} failed`]}
          />
        </dl>
        <p className="type-meta text-muted-foreground">
          Elapsed runs from its first recorded step to its last, including any time it waited.
        </p>
      </div>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-3">
        {details.state !== 'finished' && details.reason && <Item term="Why">{pauseLabel(details.outcome, details.reason)}</Item>}
        <Item term="Started">{dateTime(details.started_at)}</Item>
        <Item term="Last activity">{dateTime(details.last_activity_at)}</Item>
        <Item term="Pauses">
          {details.pauses.length === 0 ? (
            'None'
          ) : (
            <ul className="flex flex-col gap-2">
              {pausesByReason(details.pauses).map((group) => (
                <li key={group.label} className="flex flex-col">
                  <span>
                    {group.label}
                    {group.pauses.length > 1 && <span className="text-muted-foreground"> · {group.pauses.length} times</span>}
                  </span>
                  <span className="type-meta text-muted-foreground">
                    {group.pauses.map((pause, index) => (
                      <Fragment key={pause.position}>
                        {index > 0 && ', '}
                        <time dateTime={pause.at}>{timeSince(pause.at, details.started_at)}</time>
                      </Fragment>
                    ))}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Item>
        <Item term="Documents">
          {count(details.presented.length)} with content presented, {count(cited)} cited
        </Item>
      </dl>
      <div className="flex flex-col gap-3">
        <h4 className="type-ui-strong">Models</h4>
        {details.models.length === 0 ? (
          <p className="text-muted-foreground">None recorded</p>
        ) : (
          <ul aria-label="Models" className="flex flex-col gap-5">
            {details.models.map((model) => (
              <li key={`${model.role}/${model.provider}/${model.name}/${model.revision}`}>
                <ModelUsage model={model} />
              </li>
            ))}
          </ul>
        )}
        {curations > 0 && (
          <p className="type-meta text-muted-foreground">
            A curation can make several model calls; they are not counted apart.
          </p>
        )}
        {details.unusable_responses > 0 && (
          <p className="type-meta text-muted-foreground">
            {counted(details.unusable_responses, 'response')} could not be used; their model and tokens are not recorded.
          </p>
        )}
      </div>
    </div>
  )
}

/** One of the summary's figures: what it is, its value, and notes beneath it. */
function Figure({ term, value, notes = [] }: { term: string; value: string; notes?: (string | false)[] }) {
  const shown = notes.filter(Boolean)
  return (
    <div className="flex min-w-0 flex-col gap-0.5 rounded-lg bg-muted/40 px-3 py-2.5">
      <dt className="type-meta text-muted-foreground">{term}</dt>
      <dd className="type-title">{value}</dd>
      {shown.map((note) => (
        <dd key={note as string} className="type-meta text-muted-foreground">
          {note}
        </dd>
      ))}
    </div>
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

/** A model: its name, its role and what it did, its revision, and its tokens. */
function ModelUsage({ model }: { model: ModelUse }) {
  const analysing = model.role === 'analysing'
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-col gap-0.5">
        <ModelLabel provider={model.provider} providerName={model.provider_name} name={model.display_name ?? model.name} />
        {model.display_name !== null && model.display_name !== model.name && (
          <p className="text-muted-foreground">
            Model <span className="type-identifier text-foreground">{model.name}</span>
          </p>
        )}
        <p className="text-muted-foreground">
          {analysing ? 'Analyser' : 'Curator'} · {analysing ? counted(model.count, 'model call') : counted(model.count, 'curation')}
        </p>
      </div>
      {model.revision && (
        <p className="flex items-center gap-1 text-muted-foreground">
          Revision{' '}
          <span className="type-identifier text-foreground" title={model.revision}>
            {shortRevision(model.revision)}
          </span>
          {shortRevision(model.revision) !== model.revision && <CopyButton value={model.revision} label="Copy revision" />}
        </p>
      )}
      <Tokens model={model} />
    </div>
  )
}

/** A model's tokens as its provider reported them, each figure apart; one not reported, said so. */
function Tokens({ model }: { model: ModelUse }) {
  const figures = [
    ['Input', model.input_tokens],
    ['Output', model.output_tokens],
    ['Cached input', model.cached_input_tokens],
  ] as const
  if (figures.every(([, value]) => value === null)) return <p className="text-muted-foreground">Tokens not reported</p>
  return (
    <dl aria-label="Tokens" className="grid grid-cols-3 gap-2">
      {figures.map(([term, value]) => (
        <div key={term} className="flex min-w-0 flex-col">
          <dt className="type-meta text-muted-foreground">{term} tokens</dt>
          <dd className={value === null ? 'text-muted-foreground' : undefined}>{value === null ? 'Not reported' : count(value)}</dd>
        </div>
      ))}
    </dl>
  )
}
