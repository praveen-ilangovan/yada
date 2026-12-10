// What the collection panel treats specially in the page around it: what opens a collection (a click on another one
// switches the panel to it, rather than closing it first), which is also where focus returns when the panel closes.

/** The attribute marking what opens a collection's panel; its value is the collection's ID. */
export const COLLECTION_OPENER = 'data-collection-opener'

/** Focus what opens collection `id`, if it is (still) there. */
export function focusCollectionOpener(id: string | null): void {
  if (id === null) return
  globalThis.document.querySelector<HTMLElement>(`[${COLLECTION_OPENER}="${CSS.escape(id)}"]`)?.focus()
}
