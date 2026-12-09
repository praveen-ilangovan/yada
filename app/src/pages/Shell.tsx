// The shell every view shares, rendered by the root route: the navbar across the top, and below it the application's
// sidebar and beside that the view (the route's outlet), which takes the remaining width as the sidebar opens or
// closes, and fills the rest of the viewport (so a view can centre within it). It runs the app's one processing refresh and hosts the shared
// document preview, so both outlast every navigation.
import { Outlet } from '@tanstack/react-router'

import { NavbarFade } from '@/components/composite/Navbar'
import { SidebarProvider } from '@/components/ui/sidebar'
import { useProcessingRefresh } from '@/data/useProcessingRefresh'
import { AppNavbar, AppSidebar } from '@/pages/AppSidebar'
import { PreviewHost } from '@/pages/PreviewHost'

export function Shell() {
  useProcessingRefresh()
  return (
    <PreviewHost>
      <SidebarProvider className="flex-col">
        <AppNavbar />
        <div className="flex flex-1">
          <AppSidebar />
          <div className="flex min-w-0 flex-1 flex-col">
            <NavbarFade />
            <Outlet />
          </div>
        </div>
      </SidebarProvider>
    </PreviewHost>
  )
}
