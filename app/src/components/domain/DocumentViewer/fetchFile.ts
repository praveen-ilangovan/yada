// Reading a document's file for the renderers that need its bytes up front (DOCX, Markdown). PDF.js reads the file
// itself, in byte ranges.

/** The file at `source`; throws with the server's reason (its `detail`) when it cannot be read. */
export async function fetchFile(source: string, signal: AbortSignal): Promise<Response> {
  const response = await fetch(source, { signal })
  if (response.ok) return response
  let detail = `${response.status} ${response.statusText}`.trim()
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') detail = body.detail
  } catch {
    // not JSON: keep the status
  }
  throw new Error(detail)
}

export function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}
