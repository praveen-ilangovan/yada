import { describe, expect, it } from 'vitest'

import { nameMatches } from '../index.ts'

describe('nameMatches', () => {
  it('finds a contiguous piece of the name, ignoring case', () => {
    expect(nameMatches('Quarterly Financial Reports', 'financ')).toBe(true)
    expect(nameMatches('Quarterly Financial Reports', 'FINANCIAL REPORTS')).toBe(true)
    expect(nameMatches('Quarterly Financial Reports', 'quaterly')).toBe(false)
    expect(nameMatches('Field season 05', 'season 5')).toBe(false)
  })

  it('ignores surrounding whitespace in the search, but not inside it, and matches everything when blank', () => {
    expect(nameMatches('Field season 5', '  season 5 ')).toBe(true)
    expect(nameMatches('Field season 5', 'season  5')).toBe(false)
    expect(nameMatches('anything', '   ')).toBe(true)
  })

  it('ignores case as Unicode defines it, as the API does (casefold)', () => {
    expect(nameMatches('Straße', 'STRASSE')).toBe(true)
    expect(nameMatches('ΟΔΟΣ', 'οδοσ')).toBe(true)
    expect(nameMatches('ﬁnance', 'fin')).toBe(true)
  })

  it('matches an accented letter however it was typed (NFC)', () => {
    expect(nameMatches('Café notes', 'café')).toBe(true) // é stored as one character, typed as e + accent
  })
})
