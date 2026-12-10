# @yada/core

Framework-independent TypeScript shared by YADA's frontends (ADR 0006). It must not depend on React or any other UI
framework. Apps consume it from source (`"@yada/core": "workspace:*"`); there is no build step.

| Module | What it holds |
|---|---|
| `src/api/` | The API client (openapi-fetch) and one function per API call; failures are `ApiError`s with the API's message |
| `src/types/api.generated.ts` | Types generated from the API's OpenAPI schema (`openapi.json`). Never edit them by hand |
| `src/domain/` | Domain types and logic: processing status, progress descriptions, what can be retried, deleted or put in a collection, collection name rules; what a session's investigation is doing, which of ask, stop and resume apply, sources grouped by document, a conversation brought up to date with its progress, and a turn's analysis details (ADR 0013) |
| `src/api/search.ts` | The name filter every searchable list takes, and `nameMatches`: the API's matching rule, for what is already in hand |
| `src/pagination.ts` | `PaginationParams`, `PaginatedResponse<T>`, and the page size limits (`DEFAULT_PAGE_SIZE`, `MAX_PAGE_SIZE`): the contract every list follows (ADR 0008) |

Polling and caching are the app's (TanStack Query, ADR 0012), not core's.

```sh
pnpm --filter @yada/core generate:types   # after changing the API: export its schema and regenerate the types
pnpm --filter @yada/core test             # Vitest
pnpm --filter @yada/core typecheck
```

`generate:types` exports the schema from the FastAPI application directly (`python -m yada.api.openapi`), so the API
need not be running.
