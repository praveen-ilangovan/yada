// @yada/core: framework-independent TypeScript shared by YADA's frontends. No React.
export { ApiError, createYadaClient, type ClientOptions, type YadaClient } from './api/client.ts'
export { deleteDocument, getDocument, listDocuments, retryIngestion, uploadDocument } from './api/documents.ts'
export * from './domain/documents.ts'
export * from './pagination.ts'
export { watchDocuments, type WatchOptions } from './watch.ts'
export type { components, paths } from './types/api.generated.ts'
