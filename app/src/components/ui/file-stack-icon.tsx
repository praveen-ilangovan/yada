// A small fanned bundle of files: three sheets, the rear tilted anticlockwise, the middle clockwise and the front
// upright. Each sheet is FileIcon's page outline (lucide's file: rounded corners and a folded corner) at a smaller
// size, drawn with the same stroke, so the two icons read as one family. The number of sheets is fixed; it does not
// count anything.
//
// Lines hidden behind a sheet are cut away with a mask (not covered by a fill), so the icon is correct on any surface.
import { cn } from 'cn'
import { useId } from 'react'

interface Props {
  className?: string
}

// The sheets, in the 24-unit box FileIcon uses: one page shape (a little smaller than FileIcon's, so the fan fits the
// same box), the rear and middle sheets fanned about a point at the front sheet's lower centre, and the front sheet
// set lower so the tops of the sheets behind it show. The bundle ends where FileIcon's page does (y = 22).
const WIDTH = 12.5
const HEIGHT = 16.5
const FOLD = 5
const LEFT = 5.75
const TOP = 2.75
const SHEETS = [
  { name: 'rear', transform: 'rotate(-12 12 22)' },
  { name: 'middle', transform: 'rotate(10 12 22)' },
  { name: 'front', transform: 'translate(0 2.75)' },
] as const

/** A page outline with lucide file's corners: radius 2, and a 45° folded corner whose joins are rounded. */
function page(x: number, y: number, width: number, height: number, fold: number): string {
  const right = x + width
  const bottom = y + height
  return [
    `M${x + 2} ${bottom}a2 2 0 0 1-2-2V${y + 2}a2 2 0 0 1 2-2H${right - fold}`,
    `a2.4 2.4 0 0 1 1.704.706L${right - 0.706} ${y + fold - 1.706}A2.4 2.4 0 0 1 ${right} ${y + fold}`,
    `V${bottom - 2}a2 2 0 0 1-2 2z`,
  ].join('')
}

/** The fold's crease, as lucide file draws it. */
function crease(x: number, y: number, width: number, fold: number): string {
  return `M${x + width - fold} ${y}v${fold - 1}a1 1 0 0 0 1 1h${fold - 1}`
}

const OUTLINE = page(LEFT, TOP, WIDTH, HEIGHT, FOLD)
const CREASE = crease(LEFT, TOP, WIDTH, FOLD)
/** How far beyond a sheet's outline the sheets behind it are cut away: its own stroke plus a clear gap, so the
 * sheets read as separate papers rather than one thick line. */
const CUT = 3.5

export function FileStackIcon({ className }: Props) {
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cn('size-12 shrink-0', className)}
      aria-hidden
    >
      <defs>
        {SHEETS.map((sheet, index) => (
          // What of this sheet shows: everything except the sheets in front of it (and a hairline around them).
          <mask key={sheet.name} id={`${id}-${sheet.name}`} maskUnits="userSpaceOnUse" x="0" y="0" width="24" height="24">
            <rect width="24" height="24" fill="white" stroke="none" />
            {SHEETS.slice(index + 1).map((front) => (
              <path
                key={front.name}
                d={OUTLINE}
                transform={front.transform}
                fill="black"
                stroke="black"
                strokeWidth={CUT}
              />
            ))}
          </mask>
        ))}
      </defs>
      {SHEETS.map((sheet) => (
        // The mask is in the icon's own coordinates, so it goes on an untransformed group around the sheet.
        <g key={sheet.name} mask={`url(#${id}-${sheet.name})`}>
          <g transform={sheet.transform}>
            <path d={OUTLINE} />
            <path d={CREASE} />
          </g>
        </g>
      ))}
    </svg>
  )
}
