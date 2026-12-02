import type { ProcessingStatus } from '@yada/core'
import { Link } from '@tanstack/react-router'
import { useEffect, useRef, useState } from 'react'

import { CollectionList } from '@/components/composite/CollectionList'
import { DocumentGroup } from '@/components/composite/DocumentGroup'
import { DocumentList } from '@/components/composite/DocumentList'
import { LibrarySection } from '@/components/composite/LibrarySection'
import { CollectionCreator } from '@/components/domain/CollectionCreator'
import { DocumentUploader } from '@/components/domain/DocumentUploader'
import { Button } from '@/components/ui/button'
import { useCreateCollection } from '@/hooks/useCollectionMutations'
import { useCollections } from '@/hooks/useCollections'
import { useDeleteDocument, useRetryIngestion, useUploadDocument } from '@/hooks/useDocumentMutations'
import { useDocuments, type DocumentsState } from '@/hooks/useDocuments'
import { usePreview } from '@/hooks/usePreview'
import { WelcomeView } from '@/pages/WelcomeView'

// The Library (`/`): a preview of the collections (two rows, with View all leading to /collections), then the documents, each section with its action beside the heading (New
// collection, Add document) revealing its creator in place, which closes once it has created. The documents are in
// groups by status: Processing and Failed (each only when it has documents, collapsed until expanded), then the ready
// ones, loaded as the list is scrolled. It reads them (useDocuments, one list per group; useCollections), and connects
// the components to what can be done to them (the mutation hooks, whose invalidation policies keep every list
// current: deleting a document updates the collections' counts). An empty library is welcomed instead.
export function LibraryPage() {
  const processing = useDocuments({ status: PROCESSING })
  const failed = useDocuments({ status: FAILED })
  const ready = useDocuments({ status: READY })
  const groups = [processing, failed, ready]
  const documentsRead = groups.every((group) => group.documents !== null)
  const total = processing.total + failed.total + ready.total
  const loadError = groups.find((group) => group.loadError !== null)?.loadError ?? null
  const collections = useCollections()
  const upload = useUploadDocument()
  const retry = useRetryIngestion()
  const remove = useDeleteDocument()
  const createCollection = useCreateCollection()
  const preview = usePreview()

  // The Processing group is collapsed on entering the Library and expands after an upload or a retry, to show what
  // has started; otherwise only the person expands or collapses it (the processing refresh never does). Once nothing
  // is processing it disappears, and is collapsed again if it comes back by itself (an ingestion started elsewhere).
  const [processingOpen, setProcessingOpen] = useState(false)
  const processingShown = processing.total > 0
  const wasShown = useRef(processingShown)
  useEffect(() => {
    if (wasShown.current && !processingShown) setProcessingOpen(false)
    wasShown.current = processingShown
  }, [processingShown])
  // The actions resolve once the lists have been read again (their invalidation policy), so the group is there.
  const uploadDocument = async (file: File) => {
    await upload.mutateAsync(file)
    setProcessingOpen(true)
  }
  const retryIngestion = async (id: string) => {
    await retry.mutateAsync(id)
    setProcessingOpen(true)
  }

  /** A group's documents, with their actions, loading more as the end is reached. */
  const list = (group: DocumentsState) =>
    group.documents && (
      <DocumentList
        documents={group.documents}
        onRetry={retryIngestion}
        onDelete={(id) => remove.mutateAsync(id)}
        onOpen={preview.open}
        hasMore={group.hasMore}
        loadingMore={group.loadingMore}
        onLoadMore={group.loadMore}
      />
    )

  // The empty library gets the welcome; but only once both first pages have been read, without error, and both say
  // there is nothing (their totals, not the items on the page): never while loading or when the API cannot be read.
  // It is a state, not onboarding: deleting everything brings it back.
  const emptyLibrary =
    documentsRead &&
    collections.collections !== null &&
    loadError === null &&
    collections.loadError === null &&
    total === 0 &&
    collections.total === 0
  if (emptyLibrary) return <WelcomeView onUpload={uploadDocument} />
  // Until both first pages are read (or one fails), nothing is shown: neither the welcome nor the library appears
  // only to be replaced a moment later.
  const loading =
    (!documentsRead && loadError === null) || (collections.collections === null && collections.loadError === null)
  if (loading) return <main className="flex-1" aria-busy="true" />

  return (
    // The sections are 48px apart, set by this stack (the screen-reader title is positioned out of it): 24px on
    // either side of the 1px rule between them.
    <main className="mx-auto flex w-full max-w-page flex-col gap-6 px-4 py-12">
      {/* The view's title, for assistive technology: the wordmark is in the navbar. */}
      <h1 className="sr-only">Library</h1>

      <LibrarySection
        title="Collections"
        action="New collection"
        panel={(close) => (
          <CollectionCreator onCreate={(name) => createCollection.mutateAsync(name)} onCreated={close} />
        )}
      >
        {collections.loadError && (
          <p role="alert" className="my-2">
            Cannot read the collections: {collections.loadError}
          </p>
        )}
        {collections.collections === null ? (
          !collections.loadError && <p>Loading…</p>
        ) : (
          <CollectionList
            collections={collections.collections}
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
        action="Add document"
        panel={(close) => <DocumentUploader onUpload={uploadDocument} onUploaded={close} />}
      >
        {/* The groups are 32px apart, spaced by this stack alone, whether expanded or collapsed; a group that is not shown is not
            rendered, so it takes no space. */}
        <div className="flex flex-col gap-8">
          {loadError && (
            <p role="alert">
              Cannot reach the YADA API: {loadError}
            </p>
          )}
          {documentsRead && total === 0 && <p>No documents yet.</p>}
          {processing.total > 0 && (
            <DocumentGroup
              title="Processing"
              count={processing.total}
              open={processingOpen}
              onOpenChange={setProcessingOpen}
            >
              {list(processing)}
            </DocumentGroup>
          )}
          {failed.total > 0 && (
            <DocumentGroup title="Failed" count={failed.total}>
              {list(failed)}
            </DocumentGroup>
          )}
          {ready.total > 0 && (
            <div className="flex flex-col gap-4">
              {/* Named only beside another group: on its own, the documents need no heading of their own. */}
              {(processing.total > 0 || failed.total > 0) && <h3 className="text-base font-semibold">Ready</h3>}
              {list(ready)}
            </div>
          )}
        </div>
      </LibrarySection>
    </main>
  )
}

const PROCESSING: ProcessingStatus[] = ['queued', 'running']
const FAILED: ProcessingStatus[] = ['failed']
const READY: ProcessingStatus[] = ['ready']
