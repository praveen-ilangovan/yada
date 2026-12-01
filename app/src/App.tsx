import { DocumentList } from './components/DocumentList.tsx'
import { DocumentUploader } from './components/DocumentUploader.tsx'
import { useDocuments } from './hooks/useDocuments.ts'

const HEADING = 'mt-6 mb-3 text-2xl font-bold'

function App() {
  const { documents, loadError, refresh, remove, retry } = useDocuments()

  return (
    <main className="mx-auto max-w-page px-4 py-6">
      <h1 className="mb-6 leading-none">
        <span role="img" aria-label="γada" className="block aspect-wordmark w-wordmark bg-wordmark mask-wordmark" />
      </h1>

      <section aria-labelledby="upload-heading">
        <h2 id="upload-heading" className={HEADING}>Add a document</h2>
        <DocumentUploader onUploaded={refresh} />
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
          <DocumentList documents={documents} onRetry={retry} onDelete={remove} />
        )}
      </section>
    </main>
  )
}

export default App
