// The application's sidebar (shadcn/ui's Sidebar), beside every view. At the top, closing or opening it, and starting a
// new session; then the Library; then Recents (the sessions, scrolling on their own once there are more than fit);
// Settings at the bottom. Collapsed, it keeps a rail of icons (with tooltips), so every action stays at hand; on a
// narrow screen it slides over the view instead. New session and Settings are shown but not yet available: their
// views do not exist yet.
import { Link, useRouterState } from '@tanstack/react-router'
import { LibraryBig, PanelLeft, Settings, SquarePen } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from '@/components/ui/sidebar'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

export function AppSidebar() {
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const inLibrary = pathname === '/' || pathname.startsWith('/collections')
  const { setOpenMobile } = useSidebar()

  // On a narrow screen the sidebar covers the view: going somewhere closes it, to show where.
  useEffect(() => setOpenMobile(false), [pathname, setOpenMobile])

  return (
    <Sidebar collapsible="icon">
      <nav aria-label="Application" className="flex min-h-0 flex-1 flex-col">
        <SidebarHeader className="flex-row items-center justify-between group-data-[collapsible=icon]:flex-col">
          <SidebarToggle />
          <IconAction label="New session" unavailable>
            <SquarePen aria-hidden />
          </IconAction>
        </SidebarHeader>

        <SidebarGroup className="py-0">
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild isActive={inLibrary} tooltip="Library">
                <Link to="/" aria-current={inLibrary ? 'page' : undefined}>
                  <LibraryBig aria-hidden />
                  <span>Library</span>
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroup>

        {/* Recents scrolls on its own, between the Library and Settings. Empty until sessions exist. */}
        <SidebarContent>
          <SidebarGroup>
            <SidebarGroupLabel>Recents</SidebarGroupLabel>
            <SidebarGroupContent />
          </SidebarGroup>
        </SidebarContent>

        <SidebarFooter>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton aria-disabled tooltip="Settings">
                <Settings aria-hidden />
                <span>Settings</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarFooter>
      </nav>
    </Sidebar>
  )
}

/** Closes or opens the sidebar (also ⌘B or Ctrl+B), saying which it will do. */
export function SidebarToggle({ className }: { className?: string }) {
  const { open, openMobile, isMobile, toggleSidebar } = useSidebar()
  const expanded = isMobile ? openMobile : open
  return (
    <IconAction label={expanded ? 'Close sidebar' : 'Open sidebar'} onClick={toggleSidebar} className={className}>
      <PanelLeft aria-hidden />
    </IconAction>
  )
}

interface IconActionProps {
  label: string
  children: ReactNode
  onClick?: () => void
  /** Shown, and focusable (so its tooltip can be read), but doing nothing yet. */
  unavailable?: boolean
  className?: string
}

/** An icon button with its name as a tooltip (not on a narrow, touch screen, where nothing hovers). */
function IconAction({ label, children, onClick, unavailable = false, className }: IconActionProps) {
  const { isMobile } = useSidebar()
  return (
    <Tooltip open={isMobile ? false : undefined}>
      <TooltipTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={label}
          aria-disabled={unavailable || undefined}
          onClick={unavailable ? undefined : onClick}
          className={className ? `size-8 aria-disabled:opacity-50 ${className}` : 'size-8 aria-disabled:opacity-50'}
        >
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="right">{label}</TooltipContent>
    </Tooltip>
  )
}
