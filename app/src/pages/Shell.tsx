// The shell every view shares, rendered by the root route: the navbar, then the view (the route's outlet), which
// fills the rest of the viewport (so a view can centre within it). It runs the app's one processing refresh and hosts
// the shared document preview, so both outlast every navigation.
import { Outlet } from '@tanstack/react-router'

import { Navbar } from '@/components/composite/Navbar'
import { useProcessingRefresh } from '@/data/useProcessingRefresh'
import { PreviewHost } from '@/pages/PreviewHost'

export function Shell() {
  useProcessingRefresh()
  return (
    <PreviewHost>
      <div className="flex min-h-dvh flex-col">
        <Navbar />
        <Outlet />
      </div>
    </PreviewHost>
  )
}
