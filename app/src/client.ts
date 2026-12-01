// The app's API client: same origin, as Vite proxies /api to the API in development.
import { createYadaClient } from '@yada/core'

export const client = createYadaClient()
