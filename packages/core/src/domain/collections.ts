// Collections, as the API reports them, and the logic every frontend needs about them.
import type { components } from '../types/api.generated.ts'

export type Collection = components['schemas']['CollectionOut']

/** How many documents a collection holds, in words: "0 documents", "1 document", "12 documents". */
export function documentCountLabel(count: number): string {
  return `${count} ${count === 1 ? 'document' : 'documents'}`
}

/**
 * Whether a session can analyse the collection: it has documents (they are all ready, as only ready documents join a
 * collection). The API's rule (ADR 0013): creating a session for any other is refused.
 */
export function canAnalyse(collection: Collection): boolean {
  return collection.document_count > 0
}

/** A collection's name, without surrounding whitespace, has 3 to 100 characters: the API's rule (ADR 0009). */
export const COLLECTION_NAME_MIN = 3
export const COLLECTION_NAME_MAX = 100

/**
 * How many characters a collection name has, as the API counts them: Unicode code points, without surrounding
 * whitespace. (A string's `length` counts UTF-16 units instead, so "👍" would be 2.)
 */
export function collectionNameLength(name: string): number {
  return [...name.trim()].length
}

/** Where a collection name stands against the rule. */
export type CollectionNameState = 'empty' | 'too-short' | 'valid' | 'too-long'

export function collectionNameState(name: string): CollectionNameState {
  const length = collectionNameLength(name)
  if (length === 0) return 'empty'
  if (length < COLLECTION_NAME_MIN) return 'too-short'
  if (length > COLLECTION_NAME_MAX) return 'too-long'
  return 'valid'
}
