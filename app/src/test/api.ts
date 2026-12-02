// A fake YADA API for tests of pages and hooks, which reach the API through the app's client (src/client.ts). In
// tests that client is replaced (test/setup.ts) by one with an absolute base URL (Node's Request needs one; a
// browser resolves the app's relative URLs itself) and this fake as its `fetch`; each test says how it answers with
// `answer`. Components are tested with props and callbacks instead: they never use the API.

/** How the fake API answers a request; `undefined` means it has no answer (the test fails, naming the request). */
export type Handler = (request: Request, url: URL) => Response | undefined | Promise<Response | undefined>

let handler: Handler = () => undefined
/** Every request the app made, in order. */
export const requests: Request[] = []

/** Answer the app's requests with `next` from now on. */
export function answer(next: Handler): void {
  handler = next
}

/** A JSON response, as the API gives one. */
export function json(body: unknown, status = 200): Response {
  return Response.json(body, { status })
}

/** A page of items, as the API's list endpoints give one (ADR 0008). */
export function page<T>(items: T[], total = items.length, offset = 0, limit = 50) {
  return { items, total, offset, limit }
}

/**
 * The page of `items` that `url` asks for, as the API answers a list request: only the items with one of the
 * `status` values asked for (documents), and whose name contains `name` (without surrounding whitespace)
 * ignoring case (as the API matches it, near enough for tests), then `offset` and `limit` (50 by default).
 */
export function pageFor<T extends object>(items: T[], url: URL) {
  const statuses = url.searchParams.getAll('status')
  const name = url.searchParams.get('name')?.trim().toLowerCase()
  const status = (item: T) => ('processing' in item ? (item.processing as { status: string }).status : '')
  const named = (item: T) => ('name' in item ? String(item.name).toLowerCase() : '')
  const matching = items
    .filter((item) => statuses.length === 0 || statuses.includes(status(item)))
    .filter((item) => name === undefined || named(item).includes(name))
  const offset = Number(url.searchParams.get('offset') ?? 0)
  const limit = Number(url.searchParams.get('limit') ?? 50)
  return page(matching.slice(offset, offset + limit), matching.length, offset, limit)
}

/** Where the fake API is served from. */
export const FAKE_API = 'http://yada.test'

/** The fake API, as a `fetch`: it records each request and answers it with the current handler. */
export async function fakeFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const request = input instanceof Request ? input : new Request(input, init)
  requests.push(request)
  const response = await handler(request, new URL(request.url))
  if (response === undefined) throw new Error(`the fake API has no answer for ${request.method} ${request.url}`)
  return response
}

export function resetFakeApi(): void {
  handler = () => undefined
  requests.length = 0
}
