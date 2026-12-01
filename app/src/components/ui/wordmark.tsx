// The γada wordmark, drawn inline from the brand asset itself (the single source of truth, never edited here): the
// browser renders its vector path directly, which is sharper than using the asset as a CSS mask. Only the rendered
// copy changes: its fill becomes currentColor, coloured by --color-wordmark, and its fixed size gives way to CSS. Its
// shape and proportions (the viewBox) are the asset's. Give it a height; its width follows.
import { cn } from 'cn'

import asset from '@/assets/brand/yada-wordmark-black.svg?raw'

const MARKUP = asset
  .replace(/\s(width|height)="[^"]*"/g, '') // the asset's own size (2278 × 934): the caller sizes it instead
  .replace(/fill="#000000"/g, 'fill="currentColor"')

export function Wordmark({ className }: { className?: string }) {
  return (
    // The asset carries role="img", its accessible name (aria-label) and a <title>.
    <span
      className={cn('block text-wordmark *:block *:h-full *:w-auto', className)}
      dangerouslySetInnerHTML={{ __html: MARKUP }}
    />
  )
}
