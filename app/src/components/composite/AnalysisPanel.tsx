// A turn's analysis in detail, in the shell's right-hand panel (RightPanel): beside the conversation, which narrows to
// make room and stays as it is (still scrolling, still followed while another turn is analysed), or over it on a
// narrower screen. Five sections, evidence first and how it ran second: an overview; the sources with how their
// citations check out; how much of each document was presented; the activity; and its runs (each one's configured
// models and those that took part). Each section opens and closes on its own; the overview and the sources start open,
// the rest closed, their headings saying how many they hold. It closes with Escape or its close button; over the
// conversation, also with a click outside it, except on what opens a turn's details (that switches it to that turn
// instead) or in the question composer. Focus moves in when it opens; where it returns is the opener's to say. Given
// the turn, its details as they are being read, and callbacks; it fetches nothing.
import { errorMessage, type Source, type TurnDetails } from '@yada/core'
import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'

import { AnalysisActivity } from '@/components/domain/AnalysisActivity'
import { AnalysisOverview } from '@/components/domain/AnalysisOverview'
import { AnalysisRuns } from '@/components/domain/AnalysisRuns'
import { AnalysisSources } from '@/components/domain/AnalysisSources'
import { PresentedDocuments } from '@/components/domain/PresentedDocuments'
import { DETAILS_OPENER, KEEPS_PANEL_OPEN } from '@/components/domain/analysisPanelTargets'
import { RightPanel } from '@/components/composite/RightPanel'
import { counted } from '@/components/domain/analysisFormat'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { HeadingCount } from '@/components/ui/heading-count'
import { ProgressRing } from '@/components/ui/progress-ring'

interface Props {
  /** The turn whose details are shown; `null`: the panel is closed. */
  turn: { number: number; question: string } | null
  details: TurnDetails | undefined
  /** Why its details could not be read, if they could not. */
  error: unknown
  onClose: () => void
  /** Focus is to return (to what opened it): called as it closes. */
  onReturnFocus: () => void
  /** Asks for a source to be shown in the evidence viewer (over the panel, which stays open). */
  onOpenSource: (source: Source) => void
}

export function AnalysisPanel({ turn, details, error, onClose, onReturnFocus, onOpenSource }: Props) {
  return (
    <RightPanel
      open={turn !== null}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
      label={turn ? `Analysis of question ${turn.number}` : 'Analysis'}
      // A click on what opens a turn's details switches the panel to that turn, rather than closing it first; one in
      // what keeps it open (the question composer) leaves it as it is.
      keepOpenOn={`[${DETAILS_OPENER}], [${KEEPS_PANEL_OPEN}]`}
      header={
        turn && (
          <div className="flex min-w-0 flex-col gap-1.5">
            <h2 className="type-title text-foreground">Analysis of question {turn.number}</h2>
            <p className="truncate type-ui text-muted-foreground">{turn.question}</p>
          </div>
        )
      }
    >
      {turn && <Body details={details} error={error} onOpenSource={onOpenSource} />}
    </RightPanel>
  )
}

function Body({
  details,
  error,
  onOpenSource,
}: {
  details: TurnDetails | undefined
  error: unknown
  onOpenSource: (source: Source) => void
}) {
  if (details) {
    return (
      <div className="flex flex-col gap-8">
        <Section title="Overview" defaultOpen>
          <AnalysisOverview details={details} />
        </Section>
        <Section title="Sources and validation" count={[details.sources.length, 'source']} defaultOpen>
          <AnalysisSources details={details} onOpenSource={onOpenSource} />
        </Section>
        <Section title="Documents presented" count={[details.presented.length, 'document']}>
          <PresentedDocuments documents={details.presented} />
        </Section>
        <Section title="Activity" count={[details.activity.length, 'step']}>
          <AnalysisActivity steps={details.activity} />
        </Section>
        <Section title="Runs" count={[details.runs.length, 'run']}>
          <p className="type-ui text-muted-foreground">
            Each time the analysis started or resumed: the models it was configured with, and those that took part.
          </p>
          <AnalysisRuns runs={details.runs} />
        </Section>
      </div>
    )
  }
  if (error) {
    return (
      <p role="alert" className="type-ui">
        Cannot read this analysis: {errorMessage(error)}
      </p>
    )
  }
  return (
    <p className="flex items-center gap-2 type-ui text-muted-foreground">
      <ProgressRing value={null} label="Reading the analysis" className="size-4" />
      Reading the analysis…
    </p>
  )
}

/** A section of the details, opening and closing on its own; its heading says how many it holds (`count`: how many,
 * and of what). */
function Section({
  title,
  count,
  defaultOpen = false,
  children,
}: {
  title: string
  count?: [number, string]
  defaultOpen?: boolean
  children: ReactNode
}) {
  const id = `analysis-${title.toLowerCase().replaceAll(' ', '-')}`
  return (
    <Collapsible asChild defaultOpen={defaultOpen}>
      <section aria-labelledby={id} className="flex flex-col">
        <h3 id={id} className="type-title">
          <CollapsibleTrigger className="group flex w-full items-center gap-2 rounded-sm text-left focus-visible:outline-1 focus-visible:outline-offset-4">
            <ChevronRight
              aria-hidden
              className="size-5 shrink-0 text-muted-foreground transition-transform group-data-[state=open]:rotate-90 motion-reduce:transition-none"
            />
            <span>
              {title}
              {count && <HeadingCount count={count[0]} description={counted(count[0], count[1])} />}
            </span>
          </CollapsibleTrigger>
        </h3>
        <CollapsibleContent>
          <div className="flex flex-col gap-4 pt-4 md:pl-7">{children}</div>
        </CollapsibleContent>
      </section>
    </Collapsible>
  )
}
