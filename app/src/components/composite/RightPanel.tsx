// The shell's right-hand panel: what the view opens beside itself (a collection, a turn's analysis), with its header
// (the view's `header`, then Close) staying while its contents scroll on their own. The view says what it shows and
// when; the shell says where (RightPanelSlot).
// - From `xl` up it sits beside the view, in the layout, below the navbar: the view narrows to make room, and nothing
//   is covered. It closes with Close or Escape (not a click elsewhere: the view beside it stays in use).
// - Below `xl` it slides over the view from the right, below the navbar, as the sidebar's drawer does from the left,
//   its backdrop dimming only the view; it also closes with a click outside it, except on what `keepOpenOn` matches
//   (what switches its contents instead).
// Focus moves into it as it opens; as it closes, `onReturnFocus` says where it goes back.
import { XIcon } from 'lucide-react'
import { useContext, useEffect, useId, useRef, type ComponentProps, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

import { RightPanelSlot } from '@/components/composite/right-panel-slot'
import { Button } from '@/components/ui/button'
import { Sheet, SheetClose, SheetContent, SheetTitle } from '@/components/ui/sheet'
import { usePanelOverlays } from '@/hooks/use-mobile'
import { cn } from 'cn'

interface Props {
  open: boolean
  onClose: () => void
  /** Its name, for assistive technology. */
  label: string
  /** What its header shows, left of Close. */
  header: ReactNode
  children: ReactNode
  onReturnFocus?: () => void
  /** A selector for what, clicked while it slides over the view, leaves it open (it switches its contents instead). */
  keepOpenOn?: string
  /** Escape is about to close it: preventing the event keeps it open (e.g. while a field inside gives up an edit). */
  onEscapeKeyDown?: (event: KeyboardEvent) => void
}

export function RightPanel(props: Props) {
  const overlays = usePanelOverlays()
  return overlays ? <Overlaid {...props} /> : <Beside {...props} />
}

/** Beside the view, in the shell's slot (or in place where there is none, e.g. on its own in a test). */
function Beside({ open, onClose, label, header, children, onReturnFocus, onEscapeKeyDown }: Props) {
  const slot = useContext(RightPanelSlot)
  const panel = useRef<HTMLElement>(null)
  const wasOpen = useRef(false)
  const titleId = useId()

  // Focus moves in as it opens, and back (onReturnFocus) as it closes.
  useEffect(() => {
    if (open && !wasOpen.current) panel.current?.focus()
    if (!open && wasOpen.current) onReturnFocus?.()
    wasOpen.current = open
  }, [open, onReturnFocus])

  // Escape closes it, unless something above it (a dialog over the page, e.g. the document preview) takes Escape.
  useEffect(() => {
    if (!open) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return
      if (globalThis.document.querySelector('[role="dialog"][aria-modal="true"]')) return
      onEscapeKeyDown?.(event)
      if (!event.defaultPrevented) onClose()
    }
    globalThis.document.addEventListener('keydown', onKeyDown)
    return () => globalThis.document.removeEventListener('keydown', onKeyDown)
  }, [open, onClose, onEscapeKeyDown])

  if (!open) return null
  const content = (
    <section
      ref={panel}
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      tabIndex={-1}
      className="flex h-full min-h-0 flex-col outline-none"
    >
      <span id={titleId} className="sr-only">
        {label}
      </span>
      <Header header={header} close={<CloseButton onClick={onClose} />} />
      {/* Its own scroller, apart from the view's: positioned, so what is placed absolutely in it (text for assistive
          technology) stays inside it, never lengthening the page; and its scrolling, at either end, never carries on
          into the page's. */}
      <div className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain p-4">{children}</div>
    </section>
  )
  return slot ? createPortal(content, slot) : content
}

/** Over the view, from the right, below the navbar, with a backdrop over the view only. */
function Overlaid({ open, onClose, label, header, children, onReturnFocus, keepOpenOn, onEscapeKeyDown }: Props) {
  const content = useRef<HTMLDivElement>(null)
  return (
    <Sheet open={open} onOpenChange={(next) => !next && onClose()} modal={false}>
      <div
        aria-hidden
        className={cn(
          'fixed inset-0 z-30 bg-overlay backdrop-blur-sm transition-opacity duration-300',
          open ? 'opacity-100' : 'pointer-events-none opacity-0',
        )}
      />
      <SheetContent
        ref={content}
        side="right"
        showCloseButton={false}
        aria-describedby={undefined}
        className="top-(--navbar-height) h-[calc(100svh-var(--navbar-height))] w-full gap-0 outline-none sm:max-w-lg"
        onOpenAutoFocus={(event) => {
          event.preventDefault()
          content.current?.focus()
        }}
        onEscapeKeyDown={onEscapeKeyDown}
        onInteractOutside={(event) => {
          const target = event.target as Element | null
          // The navbar stays usable above it; what switches its contents leaves it open.
          if (target?.closest?.('header') || (keepOpenOn && target?.closest?.(keepOpenOn))) event.preventDefault()
        }}
        // Focus may leave for the view: it stays until dismissed.
        onFocusOutside={(event) => event.preventDefault()}
        onCloseAutoFocus={(event) => {
          event.preventDefault()
          onReturnFocus?.()
        }}
      >
        <SheetTitle className="sr-only">{label}</SheetTitle>
        <Header
          header={header}
          close={
            <SheetClose asChild>
              <CloseButton />
            </SheetClose>
          }
        />
        <div className="min-h-0 flex-1 overflow-y-auto p-4">{children}</div>
      </SheetContent>
    </Sheet>
  )
}

function Header({ header, close }: { header: ReactNode; close: ReactNode }) {
  return (
    <div className="flex min-h-16 shrink-0 items-center gap-2 border-b border-border p-4">
      <div className="flex min-w-0 flex-1 items-center gap-2">{header}</div>
      {close}
    </div>
  )
}

function CloseButton(props: ComponentProps<typeof Button>) {
  return (
    <Button type="button" variant="ghost" size="icon-sm" aria-label="Close" className="shrink-0" {...props}>
      <XIcon aria-hidden />
    </Button>
  )
}
