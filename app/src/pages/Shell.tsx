// The shell every view shares, rendered by the root route: the navbar across the top, and below it three panels: the
// application's sidebar on the left; the view (the route's outlet) in the centre, which takes the width left as either
// side opens or closes, and fills the rest of the viewport (so a view can centre within it); and, closed until the view
// opens it (RightPanel: a collection, a turn's analysis), the right-hand panel, beside the view from `xl` up (over it
// below). The view puts its context (where it is, and what belongs with it) into the navbar's contextual region
// (NavbarContext). It runs the app's one processing refresh and hosts the shared document preview, so both outlast
// every navigation.
import { Outlet } from '@tanstack/react-router'
import { useState } from 'react'

import { NavbarFade } from '@/components/composite/Navbar'
import { NavbarSlot } from '@/components/composite/navbar-slot'
import { RightPanelSlot } from '@/components/composite/right-panel-slot'
import { SidebarProvider } from '@/components/ui/sidebar'
import { useProcessingRefresh } from '@/data/useProcessingRefresh'
import { AppNavbar, AppSidebar } from '@/pages/AppSidebar'
import { PreviewHost } from '@/pages/PreviewHost'

export function Shell() {
  useProcessingRefresh()
  // The navbar's contextual region, once it is there: each view renders its context into it (NavbarContext).
  const [contextSlot, setContextSlot] = useState<HTMLElement | null>(null)
  // The right-hand panel's place beside the view, once it is there: a view's RightPanel renders into it.
  const [rightSlot, setRightSlot] = useState<HTMLElement | null>(null)
  return (
    <PreviewHost>
      <NavbarSlot.Provider value={contextSlot}>
        <RightPanelSlot.Provider value={rightSlot}>
          <SidebarProvider className="flex-col">
            <AppNavbar contextRef={setContextSlot} />
            <div className="flex flex-1">
              <AppSidebar />
              <div className="flex min-w-0 flex-1 flex-col">
                <NavbarFade />
                <Outlet />
              </div>
              {/* Below the navbar, as tall as the rest of the viewport, staying as the view scrolls; only there while
                  a panel is open in it. */}
              <aside
                ref={setRightSlot}
                className="sticky top-16 h-[calc(100svh-4rem)] w-lg shrink-0 border-l border-border empty:hidden"
              />
            </div>
          </SidebarProvider>
        </RightPanelSlot.Provider>
      </NavbarSlot.Provider>
    </PreviewHost>
  )
}
