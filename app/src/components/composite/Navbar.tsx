// The application's navigation bar: full width, kept at the top of the viewport while the page scrolls beneath it,
// with the wordmark on the left, aligned with the page's content. Its 64px are all content (the border is extra), so
// the centred wordmark sits on whole pixels. Shared by every view; for now it holds only the
// wordmark. Dialogs (z-50) open above it.
import { Wordmark } from '@/components/ui/wordmark'

export function Navbar() {
  return (
    <header className="sticky top-0 z-40 box-content h-16 border-b border-border bg-background">
      <div className="mx-auto flex h-full max-w-page items-center px-4">
        <Wordmark className="h-8" />
      </div>
    </header>
  )
}
