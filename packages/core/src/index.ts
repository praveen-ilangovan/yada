// @yada/core: framework-independent TypeScript shared by YADA's frontends. No React.
export { ApiError, createYadaClient, type ClientOptions, type YadaClient } from './api/client.ts'
export {
  addDocumentsToCollection,
  createCollection,
  getCollection,
  listCollectionDocuments,
  listCollections,
  listDocumentCollections,
  removeDocumentFromCollection,
  renameCollection,
} from './api/collections.ts'
export {
  deleteDocument,
  documentFileUrl,
  type DocumentFilters,
  getDocument,
  listDocuments,
  retryIngestion,
  uploadDocument,
} from './api/documents.ts'
export { type NameFilter } from './api/search.ts'
export * from './domain/collections.ts'
export * from './domain/documents.ts'
export * from './pagination.ts'
export { watchDocuments, type WatchOptions } from './watch.ts'
export type { components, paths } from './types/api.generated.ts'
