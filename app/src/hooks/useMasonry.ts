// A masonry layout for a CSS grid of equal columns: each item spans as many 1px rows as it is tall, plus the gap, so
// items of different heights pack into their columns. The grid places them in order (row by row, each in the first
// column that frees up after the one before), so reading and keyboard order stay the items' own. Pair it with a grid of
// `auto-rows-[1px]` and no row gap; each item's height is its first child's, measured, and kept current as it changes.
import { useLayoutEffect, useRef } from 'react'

export function useMasonry<T extends HTMLElement>(gap: number, itemCount: number) {
  const ref = useRef<T>(null)

  useLayoutEffect(() => {
    const grid = ref.current
    if (!grid) return
    const items = [...grid.children] as HTMLElement[]
    const span = (item: HTMLElement) => {
      const content = item.firstElementChild
      if (!content) return
      item.style.gridRowEnd = `span ${Math.ceil(content.getBoundingClientRect().height + gap)}`
    }
    items.forEach(span)
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const item = (entry.target as HTMLElement).parentElement
        if (item) span(item)
      }
    })
    for (const item of items) if (item.firstElementChild) observer.observe(item.firstElementChild)
    return () => observer.disconnect()
  }, [gap, itemCount])

  return ref
}
