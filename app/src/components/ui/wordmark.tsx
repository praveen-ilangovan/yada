// The γada wordmark, and the γ symbol alone, each drawn inline from its brand asset (the single source of truth, never
// edited here): the browser renders its vector path directly, which is sharper than using the asset as a CSS mask.
// Only the rendered copy changes: its fill becomes currentColor, coloured by --color-wordmark, and its fixed size gives
// way to CSS. Its shape and proportions (the viewBox) are the asset's. Give it a height; its width follows.
import { cn } from 'cn'

import symbol from '@/assets/brand/yada-symbol-black.svg?raw'
import wordmark from '@/assets/brand/yada-wordmark-black.svg?raw'

const inline = (asset: string) =>
  asset
    .replace(/\s(width|height)="[^"]*"/g, '') // the asset's own size: the caller sizes it instead
    .replace(/fill="#000000"/g, 'fill="currentColor"')

const WORDMARK = inline(wordmark)
const SYMBOL = inline(symbol)

export function Wordmark({ className }: { className?: string }) {
  return <Brand markup={WORDMARK} className={className} />
}

/** The γ alone. Its asset is cut to the glyph: 786 units tall, where the wordmark is 933.5 with γ at its foot. */
export function BrandSymbol({ className }: { className?: string }) {
  return <Brand markup={SYMBOL} className={className} />
}

function Brand({ markup, className }: { markup: string; className?: string }) {
  return (
    // Each asset carries role="img", its accessible name (aria-label) and a <title>.
    <span
      className={cn('block text-wordmark *:block *:h-full *:w-auto', className)}
      dangerouslySetInnerHTML={{ __html: markup }}
    />
  )
}
