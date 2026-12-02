import { CollectionList } from '@/components/composite/CollectionList'
import { DocumentList } from '@/components/composite/DocumentList'
import { LibrarySection } from '@/components/composite/LibrarySection'
import { CollectionCreator } from '@/components/domain/CollectionCreator'
import { DocumentUploader } from '@/components/domain/DocumentUploader'
import { useCreateCollection } from '@/hooks/useCollectionMutations'
import { useCollections } from '@/hooks/useCollections'
import { useDeleteDocument, useRetryIngestion, useUploadDocument } from '@/hooks/useDocumentMutations'
import { useDocuments } from '@/hooks/useDocuments'
import { usePreview } from '@/hooks/usePreview'
import { WelcomeView } from '@/pages/WelcomeView'

// The Library (`/`): the collections, then the documents, each section with its action beside the heading (New
// collection, Add document) revealing its creator in place, which closes once it has created. It reads them (useDocuments, useCollections), and connects
// the components to what can be done to them (the mutation hooks, whose invalidation policies keep every list
// current: deleting a document updates the collections' counts). An empty library is welcomed instead.
export function LibraryPage() {
  const { documents, total, loadError } = useDocuments()
  const collections = useCollections()
  const upload = useUploadDocument()
  const retry = useRetryIngestion()
  const remove = useDeleteDocument()
  const createCollection = useCreateCollection()
  const preview = usePreview()

  // The empty library gets the welcome; but only once both first pages have been read, without error, and both say
  // there is nothing (their totals, not the items on the page): never while loading or when the API cannot be read.
  // It is a state, not onboarding: deleting everything brings it back.
  const emptyLibrary =
    documents !== null &&
    collections.collections !== null &&
    loadError === null &&
    collections.loadError === null &&
    total === 0 &&
    collections.total === 0
  if (emptyLibrary) return <WelcomeView onUpload={(file) => upload.mutateAsync(file)} />
  // Until both first pages are read (or one fails), nothing is shown: neither the welcome nor the library appears
  // only to be replaced a moment later.
  const loading =
    (documents === null && loadError === null) || (collections.collections === null && collections.loadError === null)
  if (loading) return <main className="flex-1" aria-busy="true" />

  return (
    <main className="mx-auto w-full max-w-page px-4 py-6">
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
          <CollectionList collections={collections.collections} />
        )}
      </LibrarySection>

      <LibrarySection
        title="Documents"
        action="Add document"
        panel={(close) => <DocumentUploader onUpload={(file) => upload.mutateAsync(file)} onUploaded={close} />}
      >
        {loadError && (
          <p role="alert" className="my-2">
            Cannot reach the YADA API: {loadError}
          </p>
        )}
        {documents === null ? (
          !loadError && <p>Loading…</p>
        ) : (
          <DocumentList
            documents={documents}
            onRetry={(id) => retry.mutateAsync(id)}
            onDelete={(id) => remove.mutateAsync(id)}
            onOpen={preview.open}
          />
        )}
      </LibrarySection>
    </main>
  )
}
