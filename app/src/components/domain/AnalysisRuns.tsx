// A turn's runs, in the order they began: its start and each resume. For each, the models it was configured with, as
// recorded when it began, apart from the models that took part (from its own events, which may differ: a curator
// configured but never needed takes no part), and whether curation was performed, failed or was not needed. Runs from
// before configurations were recorded (a legacy analysis's) are one entry whose configuration is said to be
// unrecorded, never inferred. Given the runs; it fetches nothing.
import type { AnalysisRun, ConfiguredModel, ModelUse } from '@yada/core'
import { Fragment, type ReactNode } from 'react'

import { count, counted, dateTime } from '@/components/domain/analysisFormat'

interface Props {
  runs: readonly AnalysisRun[]
}

export function AnalysisRuns({ runs }: Props) {
  if (runs.length === 0) return <p className="type-ui text-muted-foreground">None recorded</p>
  return (
    <ol aria-label="Runs" className="flex flex-col gap-6">
      {runs.map((run, i) => (
        <li key={run.attempt ?? 'unrecorded'} className="flex flex-col gap-3">
          <h4 className="type-ui-strong">
            {heading(run, i)}
            {run.started_at && <span className="type-count text-muted-foreground"> · {dateTime(run.started_at)}</span>}
          </h4>
          <Run run={run} />
        </li>
      ))}
    </ol>
  )
}

/** The run in a word: whether it started the analysis or resumed it. */
function heading(run: AnalysisRun, index: number): string {
  if (run.attempt === null) return 'Before configurations were recorded'
  return index === 0 ? 'Started' : 'Resumed'
}

function Run({ run }: { run: AnalysisRun }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 type-ui type-numeric">
      <Item term="Configured">
        {run.investigator === null ? (
          <p className="text-muted-foreground">Not recorded: this run began before configurations were recorded.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            <li>
              <Configured role="Investigator" model={run.investigator} />
            </li>
            <li>
              {run.curator ? (
                <Configured role="Curator" model={run.curator} />
              ) : (
                <p>Curator: none recorded</p>
              )}
            </li>
          </ul>
        )}
      </Item>
      <Item term="Took part">
        {run.events === 0 ? (
          <p className="text-muted-foreground">Nothing recorded: it ended before its first step.</p>
        ) : run.models.length === 0 ? (
          'None recorded'
        ) : (
          <ul className="flex flex-col gap-1">
            {run.models.map((model) => (
              <li key={`${model.role}/${model.provider}/${model.name}/${model.revision}`}>
                <TookPart model={model} />
              </li>
            ))}
          </ul>
        )}
      </Item>
      <Item term="Curation">{run.events === 0 ? '—' : curation(run)}</Item>
    </dl>
  )
}

/** A configured model: how it is shown, then the model its provider names, its revision and window. */
function Configured({ role, model }: { role: string; model: ConfiguredModel }) {
  // Identifiers (the provider, the model's name, its revision) in the Technical typeface; the words around them not.
  const facts: ReactNode[] = [
    model.provider &&
      (model.name !== model.display_name ? (
        <span className="type-identifier">
          {model.provider} · {model.name}
        </span>
      ) : (
        <span className="type-identifier">{model.provider}</span>
      )),
    model.revision && (
      <>
        revision <span className="type-identifier">{model.revision}</span>
      </>
    ),
    model.context_window !== null && `${count(model.context_window)}-token window`,
    role === 'Curator' && model.profile === null && "configured by the server's settings",
  ].filter(Boolean)
  return (
    <>
      <p>
        {role}: <span className="type-identifier">{model.display_name}</span>
      </p>
      {facts.length > 0 && (
        <p className="text-muted-foreground">
          {facts.map((fact, index) => (
            <Fragment key={index}>
              {index > 0 && ' · '}
              {fact}
            </Fragment>
          ))}
        </p>
      )}
    </>
  )
}

/** A model that took part: its role, its name, and what it did. */
function TookPart({ model }: { model: ModelUse }) {
  const analysing = model.role === 'analysing'
  return (
    <p>
      {analysing ? 'Analysing' : 'Curating'}: <span className="type-identifier">{model.name}</span>{' '}
      <span className="text-muted-foreground">
        ({analysing ? counted(model.count, 'model call') : counted(model.count, 'curation')})
      </span>
    </p>
  )
}

/** Whether curation was performed, failed, or not needed (neither). Without a recorded curator, neither is only
 * that none was recorded: whether one was configured to be needed is unknown. */
function curation(run: AnalysisRun): string {
  const done = run.curations > 0 ? `Performed ${counted(run.curations, 'time')}` : null
  const failed = run.curation_failures > 0 ? `failed ${counted(run.curation_failures, 'time')}` : null
  if (done && failed) return `${done}; ${failed}`
  if (failed) return `Failed ${counted(run.curation_failures, 'time')}`
  return done ?? (run.curator === null ? 'None recorded' : 'Not needed')
}

function Item({ term, children }: { term: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className="min-w-0 wrap-break-word">{children}</dd>
    </>
  )
}
