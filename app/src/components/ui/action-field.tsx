// An input-like surface with its actions inside it, and the feedback beneath it: a field whose actions sit within it
// (e.g. choose a file and upload it, type a name and submit it). It lays things out and nothing more; what is entered,
// and what the actions do, belong to the component using it.
import { LoaderCircle } from 'lucide-react'
import { cn } from 'cn'
import type { ReactNode } from 'react'

interface ActionFieldProps {
  /** The input itself (a button, a text area, a filename…); it should take the free width (`flex-1 min-w-0`). */
  children: ReactNode
  /** The actions, on the right and vertically centred, however tall the input grows; none when absent. */
  actions?: ReactNode
  /** Whether the field is working (e.g. uploading): announced to assistive technology. */
  busy?: boolean
}

/** A bordered surface at least as tall as a control, growing with its input. Keyboard focus anywhere inside it
 * darkens its border: the input's own focus indication, in place of a ring of its own. */
export function ActionField({ children, actions, busy = false }: ActionFieldProps) {
  return (
    <div
      className="flex min-h-12 w-full items-center gap-2 rounded-xl border border-input bg-background p-1.5 transition-colors has-focus-visible:border-ring/60"
      aria-busy={busy}
    >
      {children}
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}

/** In place of the actions while the field works: a spinner and what it is doing ("Uploading…"). */
export function ActionFieldStatus({ children }: { children: ReactNode }) {
  return (
    <span role="status" className="flex h-9 items-center gap-2 px-4 type-ui-strong">
      <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />
      {children}
    </span>
  )
}

export interface Feedback {
  kind: 'success' | 'error'
  /** Words; a filename in them may be set apart (as an identifier). */
  message: ReactNode
}

/** What happened, beneath the field: errors are announced as alerts, the rest as status. */
export function FieldFeedback({ feedback, className }: { feedback: Feedback; className?: string }) {
  return (
    <p role={feedback.kind === 'error' ? 'alert' : 'status'} className={cn('mt-2 type-ui', className)}>
      {feedback.message}
    </p>
  )
}
