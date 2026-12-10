// A section of a view (the Library's Collections and Documents, a collection's Documents): its heading, with its count
// and its actions beside it, each revealing its own panel in place, below the heading (an inline reveal, not a
// dialog), then the section's contents. The panels open and close independently, in the actions' order. Opening one moves focus into it; Escape inside it, its action again, or the panel itself once
// it is done (e.g. a collection was created) closes it and returns focus to its action. Closing discards the panel,
// and whatever was entered in it. Given the actions' panels and the contents; it knows nothing of what they are.
import type { LucideIcon } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent } from '@/components/ui/collapsible'
import { HeadingCount } from '@/components/ui/heading-count'
import { cn } from 'cn'

export interface SectionAction {
  /** What the action is called, e.g. "New collection". */
  label: string
  icon: LucideIcon
  /** The panel it reveals, given a way to close itself. */
  panel: (close: () => void) => ReactNode
  /** Whether the panel is open when the section first appears (e.g. a search already in the URL). */
  defaultOpen?: boolean
  /** Called when the panel closes, however it is closed. */
  onClose?: () => void
  /** Shown as its icon alone on narrow screens (its name is still announced), so the heading's row fits. */
  iconOnlyWhenNarrow?: boolean
}

interface Props {
  title: string
  /** How many things the section holds (the API's total, or the search's matches), shown beside the title. */
  count?: number
  actions: SectionAction[]
  /** Its heading for assistive technology only, where the view's own heading already says what it holds (e.g. a
   * collection's documents): its actions then stand alone on the right, closer to the contents. */
  titleHidden?: boolean
  /** With `titleHidden`: what stands on the left of its actions instead (e.g. how many things it holds). */
  summary?: ReactNode
  children: ReactNode
}

/** What can take focus, for moving it into a panel that has just opened: never a hidden element (the uploader's file
 * input is hidden, behind its button). */
const FOCUSABLE = [
  'button:not([disabled])',
  'input:not([type="hidden"])',
  'textarea',
  'select',
  'a[href]',
  '[tabindex]:not([tabindex="-1"])',
]
  .map((selector) => `${selector}:not([hidden])`)
  .join(', ')

export function LibrarySection({
  title,
  count,
  actions,
  titleHidden = false,
  summary,
  children,
}: Props) {
  const [open, setOpen] = useState<boolean[]>(() => actions.map((action) => action.defaultOpen ?? false))
  // Where focus goes after a panel opens (into it) or closes (back to its action). A new object each time, so every
  // opening and closing moves focus, applied once the render that shows it has been committed.
  const [focus, setFocus] = useState<{ index: number; to: 'panel' | 'action' } | null>(null)
  const section = useRef<HTMLElement>(null)
  const id = useId()

  useEffect(() => {
    if (!focus) return
    const target =
      focus.to === 'panel'
        ? section.current?.querySelector(`#${CSS.escape(`${id}-panel-${focus.index}`)}`)?.querySelector<HTMLElement>(FOCUSABLE)
        : section.current?.querySelector<HTMLElement>(`#${CSS.escape(`${id}-action-${focus.index}`)}`)
    target?.focus()
  }, [focus, id])

  const change = (index: number, next: boolean) => {
    setOpen((current) => current.map((value, i) => (i === index ? next : value)))
    setFocus({ index, to: next ? 'panel' : 'action' })
    if (!next) actions[index].onClose?.()
  }

  return (
    // 24px between the heading and the contents, set by this stack; each panel brings its own 24px inside its reveal,
    // so it opens and closes smoothly.
    // The section is named by its title alone; the count is part of the heading only.
    <section
      ref={section}
      aria-labelledby={`${id}-title`}
      className={cn('flex flex-col', titleHidden ? 'gap-2' : 'gap-6')}
    >
      <div>
        {/* The title keeps its words whole: where the row is too narrow for it and its actions, the actions take a row
            of their own below it (a word longer than the whole row still breaks, rather than overflow). */}
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <h2 className={titleHidden ? 'sr-only' : 'max-w-full type-title-lg wrap-break-word'}>
            <span id={`${id}-title`}>{title}</span>
            {count !== undefined && <HeadingCount count={count} />}
          </h2>
          {titleHidden && summary}
          <div className="ml-auto flex items-center gap-1">
            {actions.map(({ label, icon: Icon, iconOnlyWhenNarrow }, index) => (
              <Button
                key={label}
                id={`${id}-action-${index}`}
                type="button"
                variant="ghost"
                size="sm"
                aria-expanded={open[index]}
                aria-controls={`${id}-panel-${index}`}
                onClick={() => change(index, !open[index])}
              >
                <Icon aria-hidden />
                <span className={iconOnlyWhenNarrow ? 'max-sm:sr-only' : undefined}>{label}</span>
              </Button>
            ))}
          </div>
        </div>
        {actions.map(({ label, panel }, index) => (
          <Collapsible key={label} id={`${id}-panel-${index}`} open={open[index]}>
            <CollapsibleContent
              onKeyDown={(event) => {
                if (event.key !== 'Escape') return
                event.stopPropagation()
                change(index, false)
              }}
            >
              <div className={titleHidden ? 'pt-2' : 'pt-6'}>{panel(() => change(index, false))}</div>
            </CollapsibleContent>
          </Collapsible>
        ))}
      </div>
      <div>{children}</div>
    </section>
  )
}
