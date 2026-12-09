// What a path that is no view shows (the router's not-found fallback): inside the shell, laid out as every view, with
// the way back to the Library above its title.
import { Page } from '@/components/ui/page'
import { BackLink } from '@/pages/BackLink'

export function NotFoundView() {
  return (
    <Page className="items-start gap-2">
      <BackLink to="/">Back to the Library</BackLink>
      <h1 className="font-display text-2xl font-bold">Page not found</h1>
    </Page>
  )
}
