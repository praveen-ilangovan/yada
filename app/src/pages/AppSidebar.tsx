// The application's sidebar (shadcn/ui's Sidebar), beside every view. At the top, closing or opening it, and starting a
// new session (New session's view); then the Library; then Recents: the sessions, most recently active first, each
// opening its session, marked while it is being investigated, with Rename and Delete in its menu, scrolling on their
// own and loading more as they are scrolled. Settings at the bottom. Collapsed, it keeps a rail of icons (with
// tooltips), so every action stays at hand, and Recents is hidden; on a narrow screen it slides over the view instead.
// Settings is shown but not yet available: its view does not exist yet.
import { Link, useNavigate, useRouterState } from '@tanstack/react-router'
import { LibraryBig, PanelLeft, Settings, SquarePen } from 'lucide-react'
import { useEffect, type ReactNode } from 'react'

import { SessionItem } from '@/components/domain/SessionItem'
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
import { useLoadMore } from '@/hooks/useLoadMore'
import { useDeleteSession, useRenameSession } from '@/hooks/useSessionMutations'
import { useSessions } from '@/hooks/useSessions'

export function AppSidebar() {
  const pathname = useRouterState({ select: (state) => state.location.pathname })
  const inLibrary = pathname === '/' || pathname.startsWith('/collections')
  const { setOpenMobile } = useSidebar()
  const navigate = useNavigate()

  // On a narrow screen the sidebar covers the view: going somewhere closes it, to show where.
  useEffect(() => setOpenMobile(false), [pathname, setOpenMobile])

  return (
    <Sidebar collapsible="icon">
      <nav aria-label="Application" className="flex min-h-0 flex-1 flex-col">
        <SidebarHeader className="flex-row items-center justify-between group-data-[collapsible=icon]:flex-col">
          <SidebarToggle />
          <IconAction label="New session" onClick={() => void navigate({ to: '/sessions/new' })}>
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

        {/* Recents scrolls on its own, between the Library and Settings; hidden on the collapsed rail. */}
        <SidebarContent>
          <SidebarGroup className="group-data-[collapsible=icon]:hidden">
            <SidebarGroupLabel>Recents</SidebarGroupLabel>
            <SidebarGroupContent>
              <Recents pathname={pathname} />
            </SidebarGroupContent>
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

/** The sessions, most recently active first, loading more as the list is scrolled. Deleting the session shown leads to
 * New session. */
function Recents({ pathname }: { pathname: string }) {
  const navigate = useNavigate()
  const { items: sessions, hasMore, loadingMore, loadMore, loadError } = useSessions()
  const rename = useRenameSession()
  const remove = useDeleteSession()
  const sentinel = useLoadMore(hasMore && !loadingMore, sessions?.length ?? 0, loadMore)

  if (loadError) return <p className="px-2 text-xs text-muted-foreground">Cannot read the sessions: {loadError}</p>
  if (!sessions) return null
  return (
    <>
      <SidebarMenu>
        {sessions.map((session) => {
          const current = pathname === `/sessions/${session.id}`
          return (
            <SessionItem
              key={session.id}
              session={session}
              current={current}
              link={(content) => (
                <Link
                  to="/sessions/$sessionId"
                  params={{ sessionId: session.id }}
                  aria-current={current ? 'page' : undefined}
                >
                  {content}
                </Link>
              )}
              onRename={(title) => rename.mutateAsync({ id: session.id, title })}
              onDelete={async () => {
                await remove.mutateAsync(session.id)
                if (current) void navigate({ to: '/sessions/new' })
              }}
            />
          )
        })}
      </SidebarMenu>
      {hasMore && <div ref={sentinel} aria-hidden className="h-px" />}
    </>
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
