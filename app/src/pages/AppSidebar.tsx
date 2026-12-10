// The application's sidebar (shadcn/ui's Sidebar), beside every view, in three regions. The primary navigation, which
// never scrolls: closing or opening it and starting a new session (New session's view) when they are here, then the
// Library. Recents: the sessions, most recently active first, each opening its session, marked while it is being
// investigated, with Rename and Delete in its menu; not there until there is a session, as tall as its sessions up to
// the room left, then scrolling on its own under its heading and loading more as it is scrolled. And a footer region at
// the foot, empty for now. Collapsed, it keeps a rail of icons (with tooltips), so every action stays at hand, and
// Recents is hidden; on a narrow screen it slides over the view instead, as a drawer. Either way it begins below the
// navbar (64px), which stays above it and usable. Closing or opening it and New session are in the navbar (AppNavbar),
// except while it is collapsed beside the view: then they are at the top of its rail, and the navbar shows the γ alone.
import { Link, useNavigate, useRouterState } from '@tanstack/react-router'
import { LibraryBig, PanelLeft, SquarePen } from 'lucide-react'
import { cn } from 'cn'
import { useEffect, type ReactNode, type Ref } from 'react'

import { Navbar } from '@/components/composite/Navbar'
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
  const { setOpenMobile, isMobile, open } = useSidebar()
  // Collapsed beside the view, its actions are on its rail; otherwise in the navbar.
  const collapsed = !isMobile && !open

  // On a narrow screen the sidebar covers the view: going somewhere closes it, to show where.
  useEffect(() => setOpenMobile(false), [pathname, setOpenMobile])

  return (
    <Sidebar collapsible="icon" className="top-(--navbar-height) h-[calc(100svh-var(--navbar-height))]">
      <nav aria-label="Application" className="flex min-h-0 flex-1 flex-col">
        {collapsed && (
          <SidebarHeader className="flex-row items-center justify-between group-data-[collapsible=icon]:flex-col">
            <SidebarToggle />
            <NewSessionAction />
          </SidebarHeader>
        )}

        <SidebarGroup className={collapsed ? 'py-0' : 'pb-0'}>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild isActive={inLibrary} tooltip="Library">
                <Link to="/" aria-current={inLibrary ? 'page' : undefined}>
                  <LibraryBig aria-hidden />
                  <span className="type-nav-item">Library</span>
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroup>

        {/* Below the Library, which never scrolls: Recents, as tall as its sessions up to the room left above the
            footer, then its list scrolls on its own under its heading; the space it leaves stays empty. Hidden on the
            collapsed rail. */}
        <SidebarContent className="overflow-hidden">
          <Recents pathname={pathname} />
        </SidebarContent>
      </nav>
      {/* The footer: its own region at the foot, in the navbar's colour, never scrolled and never reached by Recents.
          Empty for now. */}
      <SidebarFooter className="min-h-12 shrink-0 bg-navbar" />
    </Sidebar>
  )
}

/** Recents: the sessions, most recently active first, loading more as the list is scrolled; not there at all until
 * there is a session. Deleting the session shown leads to New session. */
function Recents({ pathname }: { pathname: string }) {
  const navigate = useNavigate()
  const { items: sessions, hasMore, loadingMore, loadMore, loadError } = useSessions()
  const rename = useRenameSession()
  const remove = useDeleteSession()
  const sentinel = useLoadMore(hasMore && !loadingMore, sessions?.length ?? 0, loadMore)

  if (!loadError && (!sessions || sessions.length === 0)) return null
  return (
    // The heading stays; the list below it scrolls on its own once the sidebar has no more room for it.
    <SidebarGroup className="min-h-0 group-data-[collapsible=icon]:hidden">
      <SidebarGroupLabel className="shrink-0">Recents</SidebarGroupLabel>
      <SidebarGroupContent className="min-h-0 overflow-y-auto">
        {loadError ? (
          <p className="px-2 type-meta text-muted-foreground">Cannot read the sessions: {loadError}</p>
        ) : (
          <>
            <SidebarMenu>
              {sessions?.map((session) => {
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
        )}
      </SidebarGroupContent>
    </SidebarGroup>
  )
}

/** The navbar: its application region as wide as the sidebar beside the view (expanded or collapsed, following it as
 * it opens and closes), with the wordmark and the sidebar's actions, or, beside a collapsed sidebar, the γ alone (the
 * actions are on its rail); then the view's context (`contextRef`). On a narrow screen, the wordmark, the context and
 * the actions at the right edge. */
export function AppNavbar({ contextRef }: { contextRef?: Ref<HTMLDivElement> }) {
  const { isMobile, open } = useSidebar()
  const collapsed = !isMobile && !open
  return (
    <Navbar
      compact={collapsed}
      contextRef={contextRef}
      appClassName={cn(
        'transition-[width] duration-200 ease-linear',
        collapsed ? 'md:w-(--sidebar-width-icon)' : 'md:w-(--sidebar-width)',
      )}
      actions={
        !collapsed && (
          <>
            <SidebarToggle tooltip="bottom" />
            <NewSessionAction tooltip="bottom" />
          </>
        )
      }
    />
  )
}

type TooltipSide = 'right' | 'bottom'

/** Closes or opens the sidebar (also ⌘B or Ctrl+B), saying which it will do. */
function SidebarToggle({ tooltip = 'right' }: { tooltip?: TooltipSide }) {
  const { open, openMobile, isMobile, toggleSidebar } = useSidebar()
  const expanded = isMobile ? openMobile : open
  return (
    <IconAction label={expanded ? 'Close sidebar' : 'Open sidebar'} onClick={toggleSidebar} tooltip={tooltip}>
      <PanelLeft aria-hidden />
    </IconAction>
  )
}

function NewSessionAction({ tooltip = 'right' }: { tooltip?: TooltipSide }) {
  const navigate = useNavigate()
  return (
    <IconAction label="New session" onClick={() => void navigate({ to: '/sessions/new' })} tooltip={tooltip}>
      <SquarePen aria-hidden />
    </IconAction>
  )
}

interface IconActionProps {
  label: string
  children: ReactNode
  onClick?: () => void
  /** Shown, and focusable (so its tooltip can be read), but doing nothing yet. */
  unavailable?: boolean
  /** Where its tooltip appears: beside it on the rail, below it in the navbar. */
  tooltip?: TooltipSide
}

/** An icon button with its name as a tooltip (not on a narrow, touch screen, where nothing hovers). */
function IconAction({ label, children, onClick, unavailable = false, tooltip = 'right' }: IconActionProps) {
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
          className="size-8 aria-disabled:opacity-50"
        >
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side={tooltip}>{label}</TooltipContent>
    </Tooltip>
  )
}
