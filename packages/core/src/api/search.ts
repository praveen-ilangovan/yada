// Searching a list by name (`?name=`): every list that can be searched takes the same filter, and the API matches it
// the same way (a contiguous piece of the name, ignoring case).

export interface NameFilter {
  /** Only the items whose name contains this text, ignoring case. Every item when it is absent or blank. */
  name?: string
}

/** `name` as a query parameter: left out when it is absent or blank, so the API lists every item. */
export function nameQuery(name: string | undefined): { name?: string } {
  return name !== undefined && name.trim() !== '' ? { name } : {}
}
