import { describe, expect, it } from 'vitest'

import { itemsOf, nextOffset } from './pages'

const item = (id: string) => ({ id })

describe('infinite lists over offset pages', () => {
  it('start the next page where this one ends, until the last', () => {
    expect(nextOffset({ items: [], total: 120, offset: 0, limit: 50 })).toBe(50)
    expect(nextOffset({ items: [], total: 120, offset: 100, limit: 50 })).toBeUndefined()
    expect(nextOffset({ items: [], total: 100, offset: 50, limit: 50 })).toBeUndefined()
  })

  it('show an item once when an insertion pushed it onto the next page too', () => {
    const first = { items: [item('new'), item('a'), item('b')], total: 5, offset: 0, limit: 3 }
    const second = { items: [item('b'), item('c')], total: 5, offset: 3, limit: 3 } // read before 'new' was added

    expect(itemsOf([first, second]).map((i) => i.id)).toEqual(['new', 'a', 'b', 'c'])
  })
})
