# @yada/core

Framework-independent TypeScript shared by YADA's frontends (ADR 0006). It must not depend on React or any other UI
framework. Apps consume it from source (`"@yada/core": "workspace:*"`); there is no build step.

| Module | What it holds |
|---|---|
| `src/api/` | The API client (openapi-fetch) and one function per API call; failures are `ApiError`s with the API's message |
| `src/types/api.generated.ts` | Types generated from the API's OpenAPI schema (`openapi.json`). Never edit them by hand |
| `src/domain/` | Domain types and logic: processing status, progress descriptions, what can be retried or deleted |
| `src/pagination.ts` | `PaginationParams`, `PaginatedResponse<T>`, the page size limits and `offsetOfLastPage`: the contract every list follows (ADR 0008) |
| `src/watch.ts` | `watchDocuments`: polls one page while any of its documents is queued or running, and stops when none is |

```sh
pnpm --filter @yada/core generate:types   # after changing the API: export its schema and regenerate the types
pnpm --filter @yada/core test             # Vitest
pnpm --filter @yada/core typecheck
```

`generate:types` exports the schema from the FastAPI application directly (`python -m yada.api.openapi`), so the API
need not be running.
