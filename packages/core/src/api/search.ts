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

/**
 * Whether `name` matches a search for `search`, as the API decides it (yada/names.py): the search, without
 * surrounding whitespace, is one contiguous piece of the name, both brought to the same Unicode form (NFC) and case
 * ignored as Unicode defines it. A blank search matches every name. For what is already in hand, such as a document's
 * memberships, searched alongside a list the API searches.
 *
 * JavaScript has no case folding; upper- then lower-casing comes close ("STRASSE" finds "Straße", "ﬁ" is "fi"), and a
 * final sigma is folded as Python folds it. Rare letters may still fold differently from Python.
 */
export function nameMatches(name: string, search: string): boolean {
  const wanted = search.trim()
  return wanted === '' || fold(name).includes(fold(wanted))
}

function fold(text: string): string {
  return text.normalize('NFC').toUpperCase().toLowerCase().replaceAll('ς', 'σ')
}
