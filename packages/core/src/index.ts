// @yada/core: framework-independent TypeScript shared by YADA's frontends. No React.
export {
  ApiError,
  createYadaClient,
  errorMessage,
  isTransientError,
  type ClientOptions,
  type YadaClient,
} from './api/client.ts'
export {
  addDocumentsToCollection,
  createCollection,
  deleteCollection,
  getCollection,
  listCollectionDocuments,
  listCollections,
  type EligibleFilter,
  listDocumentCollections,
  removeDocumentFromCollection,
  renameCollection,
} from './api/collections.ts'
export {
  deleteDocument,
  documentFileUrl,
  type DocumentFilters,
  getBlockLocations,
  getDocument,
  listDocuments,
  retryIngestion,
  uploadDocument,
} from './api/documents.ts'
export { getModelPreferences, listModels, setModelPreferences } from './api/models.ts'
export { nameMatches, type NameFilter } from './api/search.ts'
export {
  askQuestion,
  createSession,
  deleteSession,
  getConversation,
  getProgress,
  getSession,
  getTurnDetails,
  listSessions,
  renameSession,
  resumeSession,
  stopSession,
} from './api/sessions.ts'
export * from './domain/collections.ts'
export * from './domain/documents.ts'
export * from './domain/models.ts'
export * from './domain/analysis.ts'
export * from './domain/sessions.ts'
export * from './pagination.ts'
export type { components, paths } from './types/api.generated.ts'
