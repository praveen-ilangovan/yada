import wordmarkBlack from './assets/brand/yada-wordmark-black.svg'
import wordmarkWhite from './assets/brand/yada-wordmark-white.svg'
import { DocumentList } from './components/DocumentList.tsx'
import { UploadForm } from './components/UploadForm.tsx'
import { useDocuments } from './hooks/useDocuments.ts'

function App() {
  const { documents, loadError, upload, remove, retry } = useDocuments()

  return (
    <main className="page">
      <h1 className="wordmark">
        <picture>
          <source srcSet={wordmarkWhite} media="(prefers-color-scheme: dark)" />
          <img src={wordmarkBlack} alt="γada" />
        </picture>
      </h1>

      <section aria-labelledby="upload-heading">
        <h2 id="upload-heading">Add a document</h2>
        <UploadForm onUpload={upload} />
      </section>

      <section aria-labelledby="documents-heading">
        <h2 id="documents-heading">Documents</h2>
        {loadError && (
          <p role="alert" className="error">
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
