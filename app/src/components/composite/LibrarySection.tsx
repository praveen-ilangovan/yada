// A section of the Library: its heading, with one action beside it that reveals a panel in place, below the heading
// (an inline reveal, not a dialog), then the section's contents. Opening moves focus into the panel; Escape inside it,
// the action again, or the panel itself once it is done (e.g. a collection was created), closes it and returns focus
// to the action. Closing discards the panel, and whatever was entered in it. Given the panel and the contents; it
// knows nothing of what they are.
import { Plus } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'

interface Props {
  title: string
  /** The action beside the heading, e.g. "New collection": it reveals `panel`. */
  action: string
  /** The panel, given a way to close itself. */
  panel: (close: () => void) => ReactNode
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

export function LibrarySection({ title, action, panel, children }: Props) {
  const [open, setOpen] = useState(false)
  // Where focus goes after the panel opens (into it) or closes (back to the action). A new object each time, so
  // every opening and closing moves focus, applied once the render that shows it has been committed.
  const [focus, setFocus] = useState<{ to: 'panel' | 'action' } | null>(null)
  const content = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const heading = useId()

  useEffect(() => {
    if (focus?.to === 'panel') content.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus()
    if (focus?.to === 'action') trigger.current?.focus()
  }, [focus])

  const change = (next: boolean) => {
    setOpen(next)
    setFocus({ to: next ? 'panel' : 'action' })
  }
  const close = () => change(false)

  return (
    <section aria-labelledby={heading}>
      <Collapsible open={open} onOpenChange={change}>
        <div className="mt-6 mb-3 flex items-center justify-between gap-4">
          <h2 id={heading} className="text-2xl font-bold">
            {title}
          </h2>
          <CollapsibleTrigger asChild>
            <Button ref={trigger} type="button" variant="ghost" size="sm">
              <Plus aria-hidden />
              {action}
            </Button>
          </CollapsibleTrigger>
        </div>
        <CollapsibleContent
          ref={content}
          onKeyDown={(event) => {
            if (event.key !== 'Escape') return
            event.stopPropagation()
            close()
          }}
        >
          <div className="pb-4">{panel(close)}</div>
        </CollapsibleContent>
      </Collapsible>
      {children}
    </section>
  )
}
