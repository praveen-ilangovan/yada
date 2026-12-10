// A compact circular progress indicator: determinate when a fraction is known, indeterminate (a turning arc)
// otherwise. Drawn in the current text colour, its track in the border colour.
import { cn } from 'cn'

interface Props {
  /** How far, 0–1; null when it is not known. */
  value: number | null
  /** What is progressing, for assistive technology. */
  label: string
  className?: string
}

const RADIUS = 9
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

export function ProgressRing({ value, label, className }: Props) {
  const determinate = value !== null
  const arc = determinate ? Math.min(1, Math.max(0, value)) : 0.25
  return (
    <svg
      viewBox="0 0 24 24"
      role="progressbar"
      aria-label={label}
      aria-valuemin={determinate ? 0 : undefined}
      aria-valuemax={determinate ? 100 : undefined}
      aria-valuenow={determinate ? Math.round(arc * 100) : undefined}
      className={cn(!determinate && 'animate-spin motion-reduce:animate-none', className)}
    >
      <circle cx="12" cy="12" r={RADIUS} fill="none" strokeWidth="3" className="stroke-border" />
      <circle
        cx="12"
        cy="12"
        r={RADIUS}
        fill="none"
        strokeWidth="3"
        strokeLinecap="round"
        stroke="currentColor"
        strokeDasharray={`${arc * CIRCUMFERENCE} ${CIRCUMFERENCE}`}
        transform="rotate(-90 12 12)"
      />
    </svg>
  )
}
