// How much of a document, or of one of its sections, was presented to the model, in content blocks: a segmented bar
// in proportion to the four counts (in full, in part, not presented, unavailable), and the exact counts beside it,
// each with its fill as a key. The counts are what is read (the bar is hidden from assistive technology, which reads
// each count by its name). Kept apart, never combined into one figure: it shows what was presented, not what the
// model read or relied on, nor how good the analysis was. With `legend`, the key to the fills, said once above a list.
import type { PresentedBlocks } from '@yada/core'
import { cn } from 'cn'

import { count } from '@/components/domain/analysisFormat'
import { SegmentedBar } from '@/components/ui/segmented-bar'

const CATEGORIES = [
  { key: 'presented_in_full', label: 'In full', fill: 'coverage-full' },
  { key: 'presented_in_part', label: 'In part', fill: 'coverage-part' },
  { key: 'not_presented', label: 'Not presented', fill: 'coverage-none' },
  { key: 'unavailable', label: 'Unavailable', fill: 'coverage-unavailable' },
] as const

function Swatch({ fill }: { fill: string }) {
  return <span aria-hidden className={cn('inline-block size-2.5 shrink-0 rounded-xs border border-border', fill)} />
}

export function BlockCoverage({ blocks, className }: { blocks: PresentedBlocks; className?: string }) {
  const total = CATEGORIES.reduce((sum, { key }) => sum + blocks[key], 0)
  return (
    <span className={cn('flex flex-col gap-1.5', className)}>
      <SegmentedBar segments={CATEGORIES.map(({ key, fill }) => ({ key, value: blocks[key], className: fill }))} />
      {total === 0 ? (
        <span className="type-meta text-muted-foreground">No content blocks</span>
      ) : (
        <span className="flex flex-wrap gap-x-3 gap-y-0.5 type-meta text-muted-foreground type-numeric">
          {CATEGORIES.map(({ key, label, fill }) => (
            <span key={key} className="flex items-center gap-1">
              <Swatch fill={fill} />
              <span className="sr-only">{label}</span> {count(blocks[key])}
            </span>
          ))}
        </span>
      )}
    </span>
  )
}

/** The key to the fills, each named. */
export function BlockCoverageLegend() {
  return (
    <ul aria-label="Key" className="flex flex-wrap gap-x-4 gap-y-1 type-meta text-muted-foreground">
      {CATEGORIES.map(({ key, label, fill }) => (
        <li key={key} className="flex items-center gap-1.5">
          <Swatch fill={fill} />
          {label}
        </li>
      ))}
    </ul>
  )
}
