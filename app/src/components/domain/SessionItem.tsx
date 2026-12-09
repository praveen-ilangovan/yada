// One session in Recents: its title (which opens it), whether it is being investigated, and its actions (Rename,
// which edits the title in place; Delete, after confirming). It is given the session, the link that opens it, and what
// renaming and deleting do; it fetches nothing and knows nothing of routes or of the list around it.
import { errorMessage, investigationState, isActive, type InvestigationState, type Session } from '@yada/core'
import { Ellipsis, Pencil, Trash2 } from 'lucide-react'
import { useState, type ReactElement, type ReactNode } from 'react'

import { SessionTitleField } from '@/components/domain/SessionTitleField'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { ProgressRing } from '@/components/ui/progress-ring'
import { SidebarMenuAction, SidebarMenuButton, SidebarMenuItem } from '@/components/ui/sidebar'

interface Props {
  session: Session
  /** Whether it is the session shown. */
  current: boolean
  /** The link that opens it, around what the item shows. */
  link: (content: ReactNode) => ReactElement
  onRename: (title: string) => Promise<unknown>
  /** Deletes it (once confirmed); resolves once done, rejects with the reason it was not. */
  onDelete: () => Promise<unknown>
}

const BUSY: Partial<Record<InvestigationState, string>> = {
  queued: 'Waiting to be analysed',
  running: 'Being analysed',
  stopping: 'Stopping',
}

export function SessionItem({ session, current, link, onRename, onDelete }: Props) {
  const [renaming, setRenaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const busy = BUSY[investigationState(session, [])]

  if (renaming) {
    return (
      <SidebarMenuItem>
        <SessionTitleField
          title={session.title}
          onSubmit={onRename}
          onDone={() => setRenaming(false)}
          onCancel={() => setRenaming(false)}
        />
      </SidebarMenuItem>
    )
  }

  const remove = async () => {
    const confirmed = window.confirm(
      `Delete “${session.title}”? Its questions and answers are deleted for good; ` +
        'its collection and documents are kept.',
    )
    if (!confirmed) return
    setError(null)
    try {
      await onDelete()
    } catch (failure) {
      setError(errorMessage(failure))
    }
  }

  return (
    <SidebarMenuItem>
      <SidebarMenuButton asChild isActive={current}>
        {link(
          <>
            <span className="min-w-0 flex-1 truncate font-display font-semibold">{session.title}</span>
            {busy && <ProgressRing value={null} label={busy} className="size-4 shrink-0" />}
          </>,
        )}
      </SidebarMenuButton>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <SidebarMenuAction showOnHover aria-label={`Actions for ${session.title}`}>
            <Ellipsis aria-hidden />
          </SidebarMenuAction>
        </DropdownMenuTrigger>
        <DropdownMenuContent side="right" align="start">
          <DropdownMenuItem onSelect={() => setRenaming(true)}>
            <Pencil aria-hidden />
            Rename
          </DropdownMenuItem>
          {/* Not while it is being investigated: the API refuses, so it is not offered. */}
          <DropdownMenuItem disabled={isActive(session.investigation)} onSelect={() => void remove()}>
            <Trash2 aria-hidden />
            Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {error && (
        <p role="alert" className="px-2 pt-1 pb-2 text-xs">
          {error}
        </p>
      )}
    </SidebarMenuItem>
  )
}
