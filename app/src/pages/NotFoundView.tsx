// What a path that is no view shows (the router's not-found fallback): inside the shell, aligned with the Library's
// content, with the way back to it. Existing styles only.
import { Link } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'

export function NotFoundView() {
  return (
    <main className="mx-auto w-full max-w-page px-4 py-6">
      <h1 className="mt-6 mb-3 text-2xl font-bold">Page not found</h1>
      <Button asChild variant="link" className="px-0">
        <Link to="/">Back to the Library</Link>
      </Button>
    </main>
  )
}
