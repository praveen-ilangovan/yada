// A horizontal bar divided into segments in proportion to their values, for a part-to-whole at a glance. Decorative:
// whoever uses it states the values in words beside it (it is hidden from assistive technology). Each segment's fill
// is its own class; a segment with a value, however small, stays visible (at least a hairline wide), and one with
// none is left out. With no value at all, only the empty track shows.
import { cn } from 'cn'

export interface Segment {
  key: string
  value: number
  /** Its fill: a class giving its background. */
  className: string
}

export function SegmentedBar({ segments, className }: { segments: readonly Segment[]; className?: string }) {
  const shown = segments.filter((segment) => segment.value > 0)
  return (
    <span aria-hidden className={cn('flex h-2 w-full gap-px overflow-hidden rounded-full', shown.length === 0 && 'border border-border', className)}>
      {shown.map((segment) => (
        <span key={segment.key} className={cn('min-w-0.5 basis-0', segment.className)} style={{ flexGrow: segment.value }} />
      ))}
    </span>
  )
}
