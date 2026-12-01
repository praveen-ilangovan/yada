import type { Document } from '@yada/core'
import { useState } from 'react'

import { CollectionList } from '@/components/composite/CollectionList'
import { DocumentList } from '@/components/composite/DocumentList'
import { CollectionCreator } from '@/components/domain/CollectionCreator'
import { DocumentUploader } from '@/components/domain/DocumentUploader'
import { useCollections } from '@/hooks/useCollections'
import { useDocuments } from '@/hooks/useDocuments'
import { ViewerPreview } from '@/pages/ViewerPreview'
import { WelcomeView } from '@/pages/WelcomeView'

const HEADING = 'mt-6 mb-3 text-2xl font-bold'

// The app's one view for now: adding documents and seeing them and the collections. It holds their state
// (useDocuments, useCollections) and connects it to the components.
export function HomePage() {
  const { documents, total, loadError, upload, remove, retry } = useDocuments()
  const collections = useCollections()
  const [viewing, setViewing] = useState<Document | null>(null) // TEMPORARY: the document open in the preview

  // Deleting a document takes it out of its collections, so their counts are read again.
  const removeDocument = async (id: string) => {
    await remove(id)
    collections.refresh()
  }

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
  if (emptyLibrary) return <WelcomeView onUpload={upload} />
  // Until both first pages are read (or one fails), nothing is shown: neither the welcome nor the library appears
  // only to be replaced a moment later.
  const loading =
    (documents === null && loadError === null) || (collections.collections === null && collections.loadError === null)
  if (loading) return <main className="flex-1" aria-busy="true" />

  return (
    <main className="mx-auto w-full max-w-page px-4 py-6">
      {/* The page's title, for assistive technology: the wordmark is now in the navbar. */}
      <h1 className="sr-only">γada</h1>

      <section aria-labelledby="upload-heading">
        <h2 id="upload-heading" className={HEADING}>Add a document</h2>
        <DocumentUploader onUpload={upload} />
      </section>

      <section aria-labelledby="documents-heading">
        <h2 id="documents-heading" className={HEADING}>Documents</h2>
        {loadError && (
          <p role="alert" className="my-2">
            Cannot reach the YADA API: {loadError}
          </p>
        )}
        {documents === null ? (
          !loadError && <p>Loading…</p>
        ) : (
          <DocumentList documents={documents} onRetry={retry} onDelete={removeDocument} onOpen={setViewing} />
        )}
      </section>

      <section aria-labelledby="create-collection-heading">
        <h2 id="create-collection-heading" className={HEADING}>
          Create a collection
        </h2>
        <CollectionCreator onCreate={collections.create} />
      </section>

      <section aria-labelledby="collections-heading">
        <h2 id="collections-heading" className={HEADING}>Collections</h2>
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
      </section>
      {viewing && <ViewerPreview document={viewing} onClose={() => setViewing(null)} />}
    </main>
  )
}

