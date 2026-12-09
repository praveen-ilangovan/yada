// A file's type as a small badge (such as "PDF"), set in the monospace face: the compact counterpart of FileIcon, for
// rows and previews. Decorative: whatever names the file says what it is.
import { cn } from 'cn'

export function FileTypeBadge({ label, className }: { label: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        'inline-flex h-4.5 min-w-9 shrink-0 items-center justify-center rounded-sm border border-border px-1 font-mono text-2xs font-semibold tracking-wider text-muted-foreground',
        className,
      )}
    >
      {label}
    </span>
  )
}
