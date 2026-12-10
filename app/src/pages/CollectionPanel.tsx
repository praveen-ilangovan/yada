// One collection, opened from its card in the Library or All Collections, in the shell's right-hand panel (RightPanel):
// beside the view, which narrows to make room, or over it on a narrower screen. Its header stays: the name and how many
// documents it holds, then Rename (the name becomes its field in place), Delete (after confirming; its documents are
// kept; never the default collection) and Close. Below, its documents in the shared list, scrolling on their own and loaded as they are scrolled:
// each opens in the shared preview, and can be taken out of the collection (the document itself is kept). A click on
// another collection switches the panel to it; Escape or Close closes it, and focus goes back to the collection's card.
// With `startAnalysis` (New session), a Start analysis action leads its body: enabled only for a collection a session
// can analyse (with documents), saying why not otherwise; the session is created only when it is chosen. The shared
// mutations' invalidation policies keep every view current: the cards' counts and previews, the documents'
// memberships. `readOnly` (a session's collection, opened from its pill) makes it for inspection only: the name, the
// count and the documents, each opening in the preview, with no Rename, Delete or Remove (hidden, not disabled).
import { canAnalyse, documentCountLabel, errorMessage, type Collection } from '@yada/core'
import { Check, Pencil, Play, Trash2 } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { DocumentList } from '@/components/composite/DocumentList'
import { RightPanel } from '@/components/composite/RightPanel'
import { CollectionIcon } from '@/components/domain/CollectionIcon'
import { CollectionNameForm } from '@/components/domain/CollectionNameForm'
import { COLLECTION_OPENER } from '@/components/domain/collectionPanelTargets'
import { Button } from '@/components/ui/button'
import { HeadingCount } from '@/components/ui/heading-count'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useCollectionDocuments } from '@/hooks/useCollectionDocuments'
import { useDeleteCollection, useRemoveFromCollection, useRenameCollection } from '@/hooks/useCollectionMutations'
import { usePreview } from '@/hooks/usePreview'

interface Props {
  /** The collection shown, as the view's list has it (so a rename or a membership change shows at once); `null`: the
   * panel is closed. */
  collection: Collection | null
  onClose: () => void
  /** Focus is to return (to the collection's card): called as it closes. */
  onReturnFocus: () => void
  /** Starting an analysis of the collection (New session): what doing so does, whether it is under way, and why it
   * failed, if it did. */
  startAnalysis?: { onStart: (collection: Collection) => void; pending: boolean; error: unknown }
  /** Inspection only: no action that changes the collection or what it holds. */
  readOnly?: boolean
}

export function CollectionPanel({ collection, onClose, onReturnFocus, startAnalysis, readOnly = false }: Props) {
  // The collection whose name is being edited, and the one a deletion failed for (with why): another one shown starts
  // afresh.
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [error, setError] = useState<{ id: string; message: string } | null>(null)
  const rename = useRenameCollection()
  const remove = useDeleteCollection()
  const renaming = !readOnly && collection !== null && renamingId === collection.id

  const deleteCollection = async (shown: Collection) => {
    const confirmed = window.confirm(`Delete the collection “${shown.name}”? Its documents are kept in the Library.`)
    if (!confirmed) return
    setError(null)
    try {
      await remove.mutateAsync(shown.id)
      onClose()
    } catch (failure) {
      setError({ id: shown.id, message: errorMessage(failure) })
    }
  }

  return (
    <RightPanel
      open={collection !== null}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
      label={collection ? `Collection ${collection.name}` : 'Collection'}
      keepOpenOn={`[${COLLECTION_OPENER}]`}
      // Escape while renaming gives up the rename only (the field's own), not the panel.
      onEscapeKeyDown={(event) => renaming && event.preventDefault()}
      header={
        collection &&
        (renaming ? (
          <div className="min-w-0 flex-1">
            <CollectionNameForm
              initialName={collection.name}
              submitLabel="Rename"
              submitIcon={Check}
              busyLabel="Renaming…"
              selectOnOpen
              onSubmit={(name) => rename.mutateAsync({ id: collection.id, name })}
              onDone={() => setRenamingId(null)}
              onCancel={() => setRenamingId(null)}
            />
          </div>
        ) : (
          <>
            {/* The whole name, wrapping as it needs (the panel is where a name cut short elsewhere is read in full),
                its count after it. */}
            <h2 className="flex min-w-0 flex-1 items-baseline gap-2 type-entity-name">
              <CollectionIcon />
              <span className="min-w-0 wrap-anywhere">
                {collection.name}
                <span className="whitespace-pre type-numeric">
                  <HeadingCount count={collection.document_count} description={documentCountLabel(collection.document_count)} />
                </span>
              </span>
            </h2>
            {!readOnly && (
              <div className="flex shrink-0 items-center gap-1">
                <IconAction label="Rename collection" onClick={() => setRenamingId(collection.id)}>
                  <Pencil aria-hidden />
                </IconAction>
                {/* The default collection is never deleted (the API refuses it too). */}
                {!collection.is_default && (
                  <IconAction label="Delete collection" onClick={() => void deleteCollection(collection)}>
                    <Trash2 aria-hidden />
                  </IconAction>
                )}
              </div>
            )}
          </>
        ))
      }
    >
      {collection && (
        <div className="flex flex-col gap-3">
          {startAnalysis && <StartAnalysis collection={collection} {...startAnalysis} />}
          {error?.id === collection.id && (
            <p role="alert" className="type-ui">
              {error.message}
            </p>
          )}
          {/* A collection shown afresh reads its own documents. */}
          <CollectionDocuments key={collection.id} collection={collection} readOnly={readOnly} />
        </div>
      )}
    </RightPanel>
  )
}

/** Start analysis, for a collection a session can analyse; otherwise disabled, with why. */
function StartAnalysis({
  collection,
  onStart,
  pending,
  error,
}: {
  collection: Collection
  onStart: (collection: Collection) => void
  pending: boolean
  error: unknown
}) {
  const analysable = canAnalyse(collection)
  return (
    <div className="flex flex-col gap-2 pb-2">
      <Button
        type="button"
        className="w-full"
        disabled={!analysable || pending}
        aria-describedby={analysable ? undefined : `${collection.id}-why`}
        onClick={() => onStart(collection)}
      >
        <Play aria-hidden />
        {pending ? 'Starting…' : 'Start analysis'}
      </Button>
      {!analysable && (
        <p id={`${collection.id}-why`} className="type-ui text-muted-foreground">
          This collection has no documents yet. Add ready documents to it with Manage collections in the document list.
        </p>
      )}
      {error ? (
        <p role="alert" className="type-ui">
          Cannot start the analysis: {errorMessage(error)}
        </p>
      ) : null}
    </div>
  )
}

/** The collection's documents, in the shared list, each able to be taken out of it unless `readOnly`. */
function CollectionDocuments({ collection, readOnly }: { collection: Collection; readOnly: boolean }) {
  const members = useCollectionDocuments(collection.id)
  const removeFrom = useRemoveFromCollection()
  const preview = usePreview()

  if (members.loadError) return <p role="alert" className="type-ui">Cannot read its documents: {members.loadError}</p>
  if (members.items === null) return <p className="type-ui text-muted-foreground">Loading…</p>
  if (members.items.length === 0) {
    return <p className="type-ui text-muted-foreground">No documents in this collection yet.</p>
  }
  return (
    <DocumentList
      documents={members.items}
      onOpen={preview.open}
      onRemoveFromCollection={
        readOnly ? undefined : (documentId) => removeFrom.mutateAsync({ collectionId: collection.id, documentId })
      }
      hasMore={members.hasMore}
      loadingMore={members.loadingMore}
      onLoadMore={members.loadMore}
    />
  )
}

/** A header action: an icon button named by its tooltip. */
function IconAction({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label={label}
          onClick={onClick}
          className="text-muted-foreground hover:text-foreground"
        >
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent side="bottom">{label}</TooltipContent>
    </Tooltip>
  )
}
