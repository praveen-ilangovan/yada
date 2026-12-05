// A turn's analysis in detail, in a panel that slides in from the right over the conversation, which stays as it is
// beside it: not dimmed, still scrolling, still followed while another turn is analysed. Four sections: an overview,
// its runs (each one's configured models and those that took part), the activity, and the sources with how their
// citations check out and how much of each document was presented. It closes with Escape, its close button, or a
// click outside it, except on what opens a turn's details (that switches it to that turn instead) or in the question
// composer. Focus moves in when it opens; where it returns is the opener's to say. Given the turn, its details as they
// are being read, and callbacks; it fetches nothing.
import { errorMessage, type Source, type TurnDetails } from '@yada/core'
import type { ReactNode } from 'react'

import { AnalysisActivity } from '@/components/domain/AnalysisActivity'
import { AnalysisOverview } from '@/components/domain/AnalysisOverview'
import { AnalysisRuns } from '@/components/domain/AnalysisRuns'
import { AnalysisSources } from '@/components/domain/AnalysisSources'
import { PresentedDocuments } from '@/components/domain/PresentedDocuments'
import { DETAILS_OPENER, KEEPS_PANEL_OPEN } from '@/components/domain/analysisPanelTargets'
import { ProgressRing } from '@/components/ui/progress-ring'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'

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
    <Sheet open={turn !== null} onOpenChange={(open) => !open && onClose()} modal={false}>
      <SheetContent
        side="right"
        className="w-full gap-0 sm:max-w-lg"
        // A click on what opens a turn's details switches the panel to that turn, rather than closing it first; one
        // in what keeps it open (the question composer) leaves it as it is.
        onInteractOutside={(event) => {
          if ((event.target as Element | null)?.closest?.(`[${DETAILS_OPENER}], [${KEEPS_PANEL_OPEN}]`)) {
            event.preventDefault()
          }
        }}
        // Focus may leave for the conversation (to open another turn's details): the panel stays until dismissed.
        onFocusOutside={(event) => event.preventDefault()}
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          onReturnFocus()
        }}
      >
        {turn && (
          <>
            <SheetHeader className="border-b border-border pr-12">
              <SheetTitle>Analysis of question {turn.number}</SheetTitle>
              <SheetDescription className="truncate">{turn.question}</SheetDescription>
            </SheetHeader>
            <div className="flex-1 overflow-y-auto p-4">
              <Body details={details} error={error} onOpenSource={onOpenSource} />
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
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
      <div className="flex flex-col gap-10">
        <Section title="Overview">
          <AnalysisOverview details={details} />
        </Section>
        <Section title="Runs">
          <p className="text-sm text-muted-foreground">
            Each time the analysis started or resumed: the models it was configured with, and those that took part.
          </p>
          <AnalysisRuns runs={details.runs} />
        </Section>
        <Section title="Activity">
          <AnalysisActivity steps={details.activity} />
        </Section>
        <Section title="Sources and validation">
          <div className="flex flex-col gap-6">
            <AnalysisSources details={details} onOpenSource={onOpenSource} />
            <div className="flex flex-col gap-2">
              <h4 className="text-sm font-medium">Documents presented</h4>
              <PresentedDocuments documents={details.presented} />
            </div>
          </div>
        </Section>
      </div>
    )
  }
  if (error) {
    return (
      <p role="alert" className="text-sm">
        Cannot read this analysis: {errorMessage(error)}
      </p>
    )
  }
  return (
    <p className="flex items-center gap-2 text-sm text-muted-foreground">
      <ProgressRing value={null} label="Reading the analysis" className="size-4" />
      Reading the analysis…
    </p>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = `analysis-${title.toLowerCase().replaceAll(' ', '-')}`
  return (
    <section aria-labelledby={id} className="flex flex-col gap-4">
      <h3 id={id} className="font-semibold">
        {title}
      </h3>
      {children}
    </section>
  )
}
