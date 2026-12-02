// The shell every view shares, rendered by the root route: the application's sidebar, and beside it the navbar and
// the view (the route's outlet), which take the remaining width as the sidebar opens or closes, and fill the rest of
// the viewport (so a view can centre within it). It runs the app's one processing refresh and hosts the shared
// document preview, so both outlast every navigation.
import { Outlet } from '@tanstack/react-router'

import { Navbar } from '@/components/composite/Navbar'
import { SidebarProvider } from '@/components/ui/sidebar'
import { useProcessingRefresh } from '@/data/useProcessingRefresh'
import { AppSidebar, SidebarToggle } from '@/pages/AppSidebar'
import { PreviewHost } from '@/pages/PreviewHost'

export function Shell() {
  useProcessingRefresh()
  return (
    <PreviewHost>
      <SidebarProvider>
        <AppSidebar />
        <div className="flex min-h-svh min-w-0 flex-1 flex-col">
          {/* On a narrow screen the sidebar slides over the view: it is opened from here. */}
          <Navbar start={<SidebarToggle className="md:hidden" />} />
          <Outlet />
        </div>
      </SidebarProvider>
    </PreviewHost>
  )
}
