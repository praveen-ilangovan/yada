import type { Document, ProcessingStatus } from '@yada/core'
import { Link, useNavigate } from '@tanstack/react-router'
import { Plus, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { CollectionList } from '@/components/composite/CollectionList'
import { DocumentGroup } from '@/components/composite/DocumentGroup'
import { DocumentList } from '@/components/composite/DocumentList'
import { LibrarySection } from '@/components/composite/LibrarySection'
import { NavbarContext } from '@/components/composite/NavbarContext'
import { focusCollectionOpener } from '@/components/domain/collectionPanelTargets'
import { CollectionNameForm } from '@/components/domain/CollectionNameForm'
import { DocumentUploader } from '@/components/domain/DocumentUploader'
import { Button } from '@/components/ui/button'
import { HeadingCount } from '@/components/ui/heading-count'
import { Page, PageLoading } from '@/components/ui/page'
import { SearchField } from '@/components/ui/search-field'
import type { ListState } from '@/data/pages'
import { useCreateCollection } from '@/hooks/useCollectionMutations'
import { PREVIEW_SIZE, useCollectionPreviews } from '@/hooks/useCollectionPreviews'
import { useCollections } from '@/hooks/useCollections'
import { useEligibleCollections } from '@/hooks/useEligibleCollections'
import { useDeleteDocument, useRetryIngestion, useUploadDocument } from '@/hooks/useDocumentMutations'
import { useDocuments } from '@/hooks/useDocuments'
import { usePreview } from '@/hooks/usePreview'
import { useCreateSession } from '@/hooks/useSessionMutations'
import { useUrlSearch } from '@/hooks/useUrlSearch'
import { ManageCollections } from '@/pages/ManageCollections'
import { Breadcrumb } from '@/pages/Breadcrumb'
import { CollectionPanel } from '@/pages/CollectionPanel'
import { WelcomeView } from '@/pages/WelcomeView'
import { cn } from 'cn'

// The Library (`/`): a preview of the collections (two for each column, with View all leading to /collections), each
// opening in its panel (CollectionPanel); then the documents, each section with its actions beside the heading revealing
// their panels in place: New collection; Add document (each closes once it has created), then Search. The documents are in groups by status: Processing and
// Failed (each only when it has documents, collapsed until expanded), then the ready ones, loaded as the list is
// scrolled. A search (`?q=`, by name, any status) keeps the groups, and expands those with matches. It reads them
// (useDocuments, one list per group; useCollections), and connects the components to what can be done to them (the
// mutation hooks, whose invalidation policies keep every list current: deleting a document updates the collections'
// counts). An empty library is welcomed instead.
//
// New session (`/sessions/new`) is the same workspace in another mode (`newSession`): the navbar says New session;
// above the collections, what to do next to start an analysis, derived from what the library holds (never shown
// before it is read): select a collection when one can be analysed; otherwise create one (its field already open)
// when there are none, or add documents to one, saying why none can be analysed yet. Its collection panel leads with
// Start analysis, which creates the session and opens it; selecting a collection never does. The empty library's
// welcome invites the first analysis.
export function LibraryPage({ newSession = false }: { newSession?: boolean }) {
  const { q, searching, name, field: searchText } = useUrlSearch()
  const navigate = useNavigate()

  const processing = useDocuments({ status: PROCESSING, name })
  const failed = useDocuments({ status: FAILED, name })
  const ready = useDocuments({ status: READY, name })
  const groups = [processing, failed, ready]
  const documentsRead = groups.every((group) => group.items !== null)
  const total = processing.total + failed.total + ready.total
  const loadError = groups.find((group) => group.loadError !== null)?.loadError ?? null
  // Until a new search is applied and read, the documents shown are the last search's: dimmed, not passed off as
  // matches.
  const updating = searchText.pending || groups.some((group) => group.outdated)
  const collections = useCollections()
  // The collections the preview can show (PREVIEW_SIZE at most), each previewing its first documents.
  const collectionPreviews = useCollectionPreviews(collections.items?.slice(0, PREVIEW_SIZE) ?? [])
  const upload = useUploadDocument()
  const retry = useRetryIngestion()
  const remove = useDeleteDocument()
  const createCollection = useCreateCollection()
  const preview = usePreview()
  // New session: how many collections can be analysed (all of them, not a page), and creating the session.
  const analysable = useEligibleCollections()
  const createSession = useCreateSession()

  // The Processing group is collapsed on entering the Library and expands after an upload or a retry, to show what
  // has started; otherwise only the person expands or collapses it (the processing refresh never does). Once nothing
  // is processing it disappears, and is collapsed again if it comes back by itself (an ingestion started elsewhere).
  // Failed is collapsed on entering the Library, and expands when a document that was processing while it is open
  // fails (once for each failure: the processing refresh never expands it again, and failures already there never
  // do); otherwise only the person expands or collapses it. While searching, both are expanded whenever they have matches
  // (each new search expands them again); the person may still collapse them, and clearing the search restores how
  // they were before it. A search hiding Processing is not Processing disappearing.
  // The collection open in its panel, by ID: shown as the list has it, so it follows renames and closes if it goes.
  const [opened, setOpened] = useState<string | null>(null)
  // The last one opened: where focus returns as the panel closes (by then, none is open).
  const lastOpened = useRef<string | null>(null)
  const openedCollection = collections.items?.find((collection) => collection.id === opened)
  const [processingOpen, setProcessingOpen] = useState(false)
  const [failedOpen, setFailedOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState({ q, processing: true, failed: true })
  const duringSearch = searchOpen.q === q ? searchOpen : { q, processing: true, failed: true }
  const processingShown = processing.total > 0
  const wasShown = useRef(processingShown)
  useEffect(() => {
    if (searching) return
    if (wasShown.current && !processingShown) setProcessingOpen(false)
    wasShown.current = processingShown
  }, [processingShown, searching])

  // The documents seen processing here (and those uploaded or retried, which may fail before they are seen): one that
  // then appears among the failed expands Failed, and is forgotten.
  const watched = useRef(new Set<string>())
  const [watchedChanged, setWatchedChanged] = useState(0)
  useEffect(() => {
    for (const document of processing.items ?? []) watched.current.add(document.id)
  }, [processing.items])
  useEffect(() => {
    const failedHere = (failed.items ?? []).filter((document) => watched.current.has(document.id))
    if (failedHere.length === 0) return
    for (const document of failedHere) watched.current.delete(document.id)
    setFailedOpen(true)
  }, [failed.items, watchedChanged])
  const watch = (id: string) => {
    watched.current.add(id)
    setWatchedChanged((count) => count + 1)
  }

  // The actions resolve once the lists have been read again (their invalidation policy), so the group is there.
  const uploadDocument = async (file: File) => {
    watch((await upload.mutateAsync(file)).id)
    setProcessingOpen(true)
  }
  const retryIngestion = async (id: string) => {
    await retry.mutateAsync(id)
    watch(id)
    setProcessingOpen(true)
  }

  /** A group's documents, with their actions, loading more as the end is reached. */
  const list = (group: ListState<Document>) =>
    group.items && (
      <DocumentList
        documents={group.items}
        onRetry={retryIngestion}
        onDelete={(id) => remove.mutateAsync(id)}
        onOpen={preview.open}
        manageCollections={(document) => <ManageCollections document={document} />}
        hasMore={group.hasMore}
        loadingMore={group.loadingMore}
        onLoadMore={group.loadMore}
      />
    )

  // The empty library gets the welcome; but only once both first pages have been read, without error, and both say
  // there is nothing (their totals, not the items on the page): never while loading or when the API cannot be read.
  // It is a state, not onboarding: deleting everything brings it back.
  const emptyLibrary =
    !searching &&
    documentsRead &&
    collections.items !== null &&
    loadError === null &&
    collections.loadError === null &&
    total === 0 &&
    collections.total === 0
  // Where the view is, in the navbar's context, whatever it shows.
  const context = (
    <NavbarContext>
      <Breadcrumb heading={newSession}>{newSession ? 'New session' : 'Library'}</Breadcrumb>
    </NavbarContext>
  )
  if (emptyLibrary) {
    return (
      <>
        {context}
        {newSession ? (
          <WelcomeView
            onUpload={uploadDocument}
            title="Start your first analysis"
            description="Add documents to your Library and group them into a collection to begin."
          />
        ) : (
          <WelcomeView onUpload={uploadDocument} />
        )}
      </>
    )
  }
  const createFirst = newSession && collections.total === 0
  // Until both first pages are read (or one fails), nothing is shown: neither the welcome nor the library appears
  // only to be replaced a moment later.
  const loading =
    (!documentsRead && loadError === null) || (collections.items === null && collections.loadError === null)
  if (loading) {
    return (
      <>
        {context}
        <PageLoading />
      </>
    )
  }

  return (
    // The sections are 48px apart, set by this stack (the screen-reader title is positioned out of it): 24px on
    // either side of the 1px rule between them.
    <Page className="gap-6">
      {context}
      <CollectionPanel
        collection={openedCollection ?? null}
        onClose={() => setOpened(null)}
        onReturnFocus={() => focusCollectionOpener(lastOpened.current)}
        startAnalysis={
          newSession
            ? {
                onStart: (collection) =>
                  createSession.mutate(collection.id, {
                    onSuccess: (session) =>
                      void navigate({ to: '/sessions/$sessionId', params: { sessionId: session.id } }),
                  }),
                pending: createSession.isPending,
                error: createSession.error,
              }
            : undefined
        }
      />
      {/* The view's title, for assistive technology: the navbar shows where the view is (New session's is its
          heading there). */}
      {!newSession && <h1 className="sr-only">Library</h1>}
      {newSession && analysable.items !== null && (
        <Guidance
          analysable={analysable.total}
          collections={collections.total}
          documents={searching ? null : { ready: ready.total, processing: processing.total, failed: failed.total }}
        />
      )}

      <LibrarySection
        // New session with no collection yet: its field is open, ready for the first one.
        key={createFirst ? 'first collection' : 'collections'}
        title="Collections"
        count={collections.total}
        actions={[
          {
            label: 'New collection',
            icon: Plus,
            defaultOpen: createFirst,
            panel: (close) => (
              <CollectionNameForm onSubmit={(text) => createCollection.mutateAsync(text)} onDone={close} />
            ),
          },
        ]}
      >
        {collections.loadError && (
          <p role="alert" className="my-2">
            Cannot read the collections: {collections.loadError}
          </p>
        )}
        {collections.items === null ? (
          !collections.loadError && <p>Loading…</p>
        ) : (
          <CollectionList
            collections={collections.items}
            previews={collectionPreviews}
            onOpen={(collection) => {
              lastOpened.current = collection.id
              setOpened(collection.id)
            }}
            selectedId={opened}
            preview
            viewAll={
              <Button asChild variant="link" className="h-auto px-0">
                <Link to="/collections">View all</Link>
              </Button>
            }
          />
        )}
      </LibrarySection>

      <hr />

      <LibrarySection
        title="Documents"
        count={total}
        actions={[
          {
            label: 'Add document',
            icon: Plus,
            panel: (close) => <DocumentUploader onUpload={uploadDocument} onUploaded={close} />,
          },
          {
            // Open when the Library opens with a search; closing it clears the search.
            label: 'Search',
            icon: Search,
            iconOnlyWhenNarrow: true,
            defaultOpen: searching,
            onClose: searchText.clear,
            panel: () => (
              <SearchField
                label="Search documents"
                placeholder="Search documents by name…"
                value={searchText.text}
                onChange={searchText.change}
                busy={updating}
              />
            ),
          },
        ]}
      >
        {/* The groups are 32px apart, spaced by this stack alone, whether expanded or collapsed; a group that is not shown is not
            rendered, so it takes no space. */}
        <div
          aria-busy={updating}
          className={cn('flex flex-col gap-8 transition-opacity motion-reduce:transition-none', updating && 'opacity-50')}
        >
          {loadError && (
            <p role="alert">
              Cannot reach the YADA API: {loadError}
            </p>
          )}
          {documentsRead && total === 0 && (searching ? <p>No documents match “{q}”.</p> : <p>No documents yet.</p>)}
          {processing.total > 0 && (
            <DocumentGroup
              title="Processing"
              count={processing.total}
              open={searching ? duringSearch.processing : processingOpen}
              onOpenChange={(open) =>
                searching ? setSearchOpen({ ...duringSearch, processing: open }) : setProcessingOpen(open)
              }
            >
              {list(processing)}
            </DocumentGroup>
          )}
          {failed.total > 0 && (
            <DocumentGroup
              title="Failed"
              count={failed.total}
              open={searching ? duringSearch.failed : failedOpen}
              onOpenChange={(open) => (searching ? setSearchOpen({ ...duringSearch, failed: open }) : setFailedOpen(open))}
            >
              {list(failed)}
            </DocumentGroup>
          )}
          {ready.total > 0 && (
            <div className="flex flex-col gap-4">
              {/* Named only beside another group: on its own, the documents need no heading of their own. */}
              {(processing.total > 0 || failed.total > 0) && (
                <h3 className="text-base font-semibold">
                  Ready
                  <HeadingCount count={ready.total} />
                </h3>
              )}
              {list(ready)}
            </div>
          )}
        </div>
      </LibrarySection>
    </Page>
  )
}

const PROCESSING: ProcessingStatus[] = ['queued', 'running']
const FAILED: ProcessingStatus[] = ['failed']
const READY: ProcessingStatus[] = ['ready']

/** What to do next to start an analysis (New session), from what the library holds: `documents` by status, when known
 * (not while searching, which narrows them). */
function Guidance({
  analysable,
  collections,
  documents,
}: {
  analysable: number
  collections: number
  documents: { ready: number; processing: number; failed: number } | null
}) {
  if (analysable > 0) return <p className="text-muted-foreground">Select a collection to start your analysis.</p>
  const [title, why] =
    collections === 0
      ? ['Create a collection to start your analysis.', 'Group the documents you want to analyse into a collection.']
      : ['Add documents to a collection to start your analysis.', whyNoneAnalysable(documents)]
  return (
    <div className="flex flex-col gap-1">
      <p className="text-lg font-medium">{title}</p>
      {why && <p className="text-muted-foreground">{why}</p>}
    </div>
  )
}

/** Why no collection can be analysed yet, when collections exist: they are all empty, for this reason. */
function whyNoneAnalysable(documents: { ready: number; processing: number; failed: number } | null): string | null {
  if (documents === null) return null
  if (documents.ready > 0) return 'Your collections are empty: add ready documents to one with Manage collections.'
  if (documents.processing > 0) {
    return 'Your collections are empty, and your documents are still being processed: once ready, they can be added.'
  }
  if (documents.failed > 0) {
    return 'Your collections are empty, and your documents could not be processed: retry them, or add others.'
  }
  return 'Your collections are empty: add documents to the Library, then add them to a collection.'
}
