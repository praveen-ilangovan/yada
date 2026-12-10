// One turn of a conversation, as ChatGPT lays one out: the question in a bubble on the right; then, on the page itself
// (no bubble or card), what became of it. While it is being analysed, its activity, inline, as it happens. Once it is
// not, only its answer (Markdown, with its inline citations), or why it paused or stopped in place of one, and a quiet
// warning when its citations do not all resolve: its activity, sources and validation are in its analysis details.
// Clicking the answer (unless the click selects text or follows a link), the warning, or the details button (shown on
// hover and focus, for the keyboard and screen readers; always, where there is no hover) asks to open them. Given the
// turn, whether it is being analysed now, and whether its details are the ones showing; it fetches nothing.
import type { InvestigationPhase, Turn } from '@yada/core'
import { PanelRight } from 'lucide-react'
import type { MouseEvent } from 'react'

import { ActivitySection } from '@/components/domain/ActivitySection'
import { QuestionBubble } from '@/components/domain/QuestionBubble'
import { DETAILS_OPENER, detailsButtonId } from '@/components/domain/analysisPanelTargets'
import { Button } from '@/components/ui/button'
import { MarkdownContent } from '@/components/ui/markdown'
import { cn } from 'cn'

interface Props {
  turn: Turn
  /** Whether it is the turn being analysed now: its activity shows inline, and it has no details to open yet. */
  investigating: boolean
  /** While it is being investigated: when this run began (its job's start, a resume's own); `null` until known. */
  runStartedAt?: string | null
  /** While it is being investigated: what its run is doing now, as recorded; `null` when none is. */
  phase?: InvestigationPhase | null
  /** Whether its details are the ones the analysis panel is showing. */
  selected: boolean
  /** Whether the analysis panel is showing any turn's details (the answer then takes the full width). */
  detailsShowing: boolean
  /** Asks for its details; not called while it is being analysed. */
  onOpenDetails: () => void
}

/** A range of citation keys ("S1–S4", "S3-5"), kept on one line so it never breaks after its dash. */
const CITATION_RANGE = /S\d+\s*[-\u2010\u2011\u2013\u2014\u2212]\s*S?\d+/

/** What an answer's citations failing to resolve means, said quietly: that they could not be checked, never that the
 * answer is wrong (or, when they do resolve, right). */
const CITATION_WARNING: Record<'partially_valid' | 'unverifiable', string> = {
  partially_valid: 'Some citations could not be verified.',
  unverifiable: 'The citations could not be verified.',
}

export function TurnView({
  turn,
  investigating,
  runStartedAt = null,
  phase = null,
  selected,
  detailsShowing,
  onOpenDetails,
}: Props) {
  const label = `Question ${turn.number}`
  if (investigating) {
    return (
      <article aria-label={label} className="flex flex-col gap-6">
        <QuestionBubble question={turn.question} />
        <ActivitySection activity={turn.activity} runStartedAt={runStartedAt} phase={phase} />
      </article>
    )
  }

  /** A click on the answer opens the details, unless it ends a selection of its text or is on a link or button. */
  function clicked(event: MouseEvent<HTMLDivElement>) {
    if ((event.target as Element).closest('a, button')) return
    if (!(globalThis.getSelection?.()?.isCollapsed ?? true)) return
    onOpenDetails()
  }

  const warning = turn.validation === 'partially_valid' || turn.validation === 'unverifiable' ? turn.validation : null
  return (
    <article aria-label={label} aria-current={selected || undefined} className="flex flex-col gap-6">
      <QuestionBubble question={turn.question} />
      {/* The answer's area: marked while its details show, wider than its text by the padding it is marked with. */}
      <div
        {...{ [DETAILS_OPENER]: '' }}
        onClick={clicked}
        className={cn(
          'group/turn -mx-3 flex flex-col gap-3 rounded-xl px-3 py-2 transition-colors motion-reduce:transition-none',
          selected && 'bg-muted/60',
        )}
      >
        {turn.answer && (
          // Its width: from md, at most 80% of the conversation's while no analysis details show, all of it while they
          // do; all of it on a phone. Tables and code blocks keep within it and scroll (MarkdownContent).
          <div className={cn('type-reading wrap-break-word', !detailsShowing && 'md:max-w-[80%]')}>
            <MarkdownContent keepTogether={CITATION_RANGE}>{turn.answer}</MarkdownContent>
          </div>
        )}
        {turn.state !== 'finished' && turn.reason && <p className="type-ui text-muted-foreground">{turn.reason}</p>}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {warning && (
            <button
              type="button"
              onClick={onOpenDetails}
              className="rounded-sm text-left type-ui text-muted-foreground underline-offset-4 hover:underline focus-visible:outline-1 focus-visible:outline-offset-4"
            >
              {CITATION_WARNING[warning]}
            </button>
          )}
          <Button
            variant="ghost"
            size="sm"
            id={detailsButtonId(turn.number)}
            onClick={onOpenDetails}
            aria-label={`Analysis details for question ${turn.number}`}
            className={cn(
              '-ml-2 text-muted-foreground opacity-0 group-hover/turn:opacity-100 focus-visible:opacity-100 hover-none:opacity-100',
              selected && 'opacity-100',
            )}
          >
            <PanelRight aria-hidden />
            Analysis details
          </Button>
        </div>
      </div>
    </article>
  )
}
