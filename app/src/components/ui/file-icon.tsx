// A file: one page shape, the same size for every kind of file, with a short label (such as its extension) stamped
// inside the page.
import { File } from 'lucide-react'

interface Props {
  /** The label to stamp, e.g. "PDF". */
  label: string
}

export function FileIcon({ label }: Props) {
  return (
    <span className="relative inline-flex size-12 shrink-0" aria-hidden>
      <File className="size-12" strokeWidth={1} />
      <span className="absolute bottom-2.5 left-1/2 -translate-x-1/2 rounded-sm bg-foreground px-px py-px text-2xs font-semibold text-background">
        {label}
      </span>
    </span>
  )
}
