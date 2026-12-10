// A fake IntersectionObserver for tests (jsdom has none): nothing comes into view by itself; `scrollToEnd` brings
// every observed element into view, as scrolling to the end of a list would its sentinel. Once there, an element
// observed afterwards is reported in view at once, as a browser reports an observed element's first state.

const observers = new Set<FakeIntersectionObserver>()
let atEnd = false

export class FakeIntersectionObserver {
  readonly root = null
  readonly rootMargin = '0px'
  readonly thresholds = [0]
  private readonly elements = new Set<Element>()
  private readonly callback: IntersectionObserverCallback

  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback
    observers.add(this)
  }

  observe(element: Element): void {
    this.elements.add(element)
    if (atEnd) queueMicrotask(() => this.intersect())
  }

  unobserve(element: Element): void {
    this.elements.delete(element)
  }

  disconnect(): void {
    this.elements.clear()
    observers.delete(this)
  }

  takeRecords(): IntersectionObserverEntry[] {
    return []
  }

  /** Report every observed element as in view. */
  intersect(): void {
    const entries = [...this.elements].map((target) => ({ target, isIntersecting: true }) as IntersectionObserverEntry)
    if (entries.length > 0) this.callback(entries, this as unknown as IntersectionObserver)
  }
}

/** Scroll to the end: every observed element comes into view. */
export function scrollToEnd(): void {
  atEnd = true
  for (const observer of [...observers]) observer.intersect()
}

export function resetIntersections(): void {
  atEnd = false
  observers.clear()
}
