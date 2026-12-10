// A turn's runs, in the order they began: its start and each resume. Each shows at once what defines it: which run
// (started or resumed, and when), its analyser and curator as configured, and whether curation was performed, failed
// or was not needed; it expands to the rest: each configured model in full (its profile, the model its provider names,
// its revision, context window and output limit) apart from the models that took part (from its own events, which may
// differ: a curator configured but never needed takes no part), and how many events it recorded. Runs from before
// configurations were recorded (a legacy analysis's) are one entry whose configuration is said to be unrecorded,
// never inferred. Given the runs; it fetches nothing.
import type { AnalysisRun, ConfiguredModel, ModelUse } from '@yada/core'
import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'

import { ModelLabel } from '@/components/domain/ModelLabel'
import { count, counted, dateTime } from '@/components/domain/analysisFormat'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'

interface Props {
  runs: readonly AnalysisRun[]
}

export function AnalysisRuns({ runs }: Props) {
  if (runs.length === 0) return <p className="type-ui text-muted-foreground">None recorded</p>
  return (
    <ol aria-label="Runs" className="flex flex-col gap-5 type-ui type-numeric">
      {runs.map((run, i) => (
        <li key={run.attempt ?? 'unrecorded'}>
          <Run run={run} index={i} />
        </li>
      ))}
    </ol>
  )
}

/** The run in a few words: which it is, and whether it started the analysis or resumed it. */
function heading(run: AnalysisRun, index: number): string {
  if (run.attempt === null) return 'Before configurations were recorded'
  return `Run ${run.attempt} · ${index === 0 ? 'Started' : 'Resumed'}`
}

function Run({ run, index }: { run: AnalysisRun; index: number }) {
  const unrecorded = run.investigator === null
  return (
    <Collapsible className="flex flex-col gap-2">
      <h4>
        <CollapsibleTrigger className="group flex w-full items-start gap-1.5 rounded-sm text-left focus-visible:outline-1 focus-visible:outline-offset-4">
          <ChevronRight
            aria-hidden
            className="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform group-data-[state=open]:rotate-90 motion-reduce:transition-none"
          />
          <span>
            <span className="type-ui-strong">{heading(run, index)}</span>
            {run.started_at && <span className="text-muted-foreground"> · {dateTime(run.started_at)}</span>}
          </span>
        </CollapsibleTrigger>
      </h4>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1 pl-5.5">
        <Item term="Analyser">
          {run.investigator ? (
            <ModelLabel
              provider={run.investigator.provider}
              providerName={run.investigator.provider_name}
              name={run.investigator.display_name}
            />
          ) : (
            <span className="text-muted-foreground">Not recorded</span>
          )}
        </Item>
        <Item term="Curator">
          {run.curator ? (
            <ModelLabel provider={run.curator.provider} providerName={run.curator.provider_name} name={run.curator.display_name} />
          ) : (
            <span className="text-muted-foreground">{unrecorded ? 'Not recorded' : 'None recorded'}</span>
          )}
        </Item>
        <Item term="Curation">{run.events === 0 ? '—' : curation(run)}</Item>
      </dl>
      <CollapsibleContent>
        <div className="flex flex-col gap-4 pt-2 pl-5.5">
          <Group title="Configured">
            {unrecorded ? (
              <p className="text-muted-foreground">Not recorded: this run began before configurations were recorded.</p>
            ) : (
              <>
                {run.investigator && <Configured role="Analyser" model={run.investigator} />}
                {run.curator ? <Configured role="Curator" model={run.curator} /> : <p>Curator: none recorded</p>}
              </>
            )}
          </Group>
          <Group title="Took part">
            {run.events === 0 ? (
              <p className="text-muted-foreground">Nothing recorded: it ended before its first step.</p>
            ) : run.models.length === 0 ? (
              <p className="text-muted-foreground">None recorded</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {run.models.map((model) => (
                  <li key={`${model.role}/${model.provider}/${model.name}/${model.revision}`}>
                    <TookPart model={model} />
                  </li>
                ))}
              </ul>
            )}
          </Group>
          <p className="text-muted-foreground">{counted(run.events, 'event')} recorded</p>
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <h5 className="type-meta-strong text-muted-foreground">{title}</h5>
      {children}
    </div>
  )
}

/** A configured model, in full: how it is shown, the model its provider names, its profile, revision and limits. */
function Configured({ role, model }: { role: string; model: ConfiguredModel }) {
  return (
    <div className="flex flex-col gap-1">
      <p>
        <span className="text-muted-foreground">{role}: </span>
        <ModelLabel provider={model.provider} providerName={model.provider_name} name={model.display_name} />
      </p>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-0.5 pl-3 type-meta">
        {model.name !== model.display_name && <Item term="Model">{<span className="type-identifier">{model.name}</span>}</Item>}
        <Item term="Protocol">
          {model.provider === null ? (
            <span className="text-muted-foreground">Not recorded</span>
          ) : (
            <span className="type-identifier">{model.provider}</span>
          )}
        </Item>
        <Item term="Profile">
          {model.profile === null ? (
            <span className="text-muted-foreground">Configured by the server's settings</span>
          ) : (
            <span className="type-identifier">{model.profile}</span>
          )}
        </Item>
        {model.revision && <Item term="Revision">{<span className="type-identifier">{model.revision}</span>}</Item>}
        <Item term="Context window">{model.context_window === null ? 'Not recorded' : `${count(model.context_window)} tokens`}</Item>
        <Item term="Output limit">
          {model.max_output_tokens === null ? 'Not recorded' : `${count(model.max_output_tokens)} tokens`}
        </Item>
      </dl>
    </div>
  )
}

/** A model that took part: its role, its name, and what it did. */
function TookPart({ model }: { model: ModelUse }) {
  const analysing = model.role === 'analysing'
  return (
    <p>
      <span className="text-muted-foreground">{analysing ? 'Analyser' : 'Curator'}: </span>
      <ModelLabel provider={model.provider} providerName={model.provider_name} name={model.display_name ?? model.name} />{' '}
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
