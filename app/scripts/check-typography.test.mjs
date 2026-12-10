// The typography check (check-typography.mjs): what it rejects, what it allows, and how an exception is declared.
import { mkdtempSync, mkdirSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

import { describe, expect, it } from 'vitest'

import { bannedUtilities, check, sourceFiles } from './check-typography.mjs'

const tsx = (line) => check(line, 'src/components/Example.tsx')
const found = (line) => tsx(line).violations.flatMap((violation) => violation.found)

describe('the typography check', () => {
  it.each([
    ['a size', 'text-sm'],
    ['a weight', 'font-semibold'],
    ['a family', 'font-mono'],
    ['a role family', 'font-display'],
    ['a line height', 'leading-6'],
    ['a letter spacing', 'tracking-wider'],
    ['a style', 'italic'],
    ['a case', 'uppercase'],
    ['a numeric feature', 'tabular-nums'],
  ])('rejects %s used directly (%s)', (_, utility) => {
    expect(found(`<p className="flex ${utility} text-muted-foreground">`)).toEqual([utility])
  })

  it.each(['md:text-sm', 'hover:font-medium', 'data-[active=true]:font-medium', 'group-hover/menu:underline italic', '!text-lg'])(
    'rejects one behind a variant or importance (%s)',
    (classes) => {
      expect(found(`<p className="${classes}">`)).toHaveLength(1)
    },
  )

  it.each(['text-[15px]', 'text-[1.1rem]', 'text-sm/6', 'leading-[1.3]', 'font-[550]', 'tracking-[0.1em]', '[font-feature-settings:"tnum"]'])(
    'rejects an arbitrary value (%s)',
    (utility) => {
      expect(found(`cn('px-2', '${utility}')`)).toEqual([utility])
    },
  )

  it('finds them in every kind of string: class lists, cn() and cva() arguments, template literals', () => {
    expect(found("const variants = { sm: 'h-7 text-xs' }")).toEqual(['text-xs'])
    expect(found('className={`flex ${open ? "font-bold" : ""}`}')).toEqual(['font-bold'])
  })

  it.each(['style={{ fontSize: 12 }}', "style={{ lineHeight: '1.2' }}", 'style={{ letterSpacing: 1 }}', "style={{ fontFamily: 'x' }}"])(
    'rejects a typography property in an inline style (%s)',
    (line) => {
      expect(found(line)).toHaveLength(1)
    },
  )

  it('rejects typography in a stylesheet other than typography.css, and allows it there', () => {
    const css = 'p {\n  font-size: 12px;\n  line-height: 1.2;\n}\n@font-face { font-family: X; }\n.a { @apply text-sm text-foreground; }'
    expect(check(css, 'src/other.css').violations.map((violation) => violation.line)).toEqual([2, 3, 5, 6])
    expect(check(css, 'src/typography.css').violations).toEqual([])
  })

  it.each([
    'text-muted-foreground',
    'text-foreground/80',
    'text-[#9cb080]',
    'text-left',
    'text-center',
    'truncate',
    'wrap-anywhere',
    'wrap-break-word',
    'text-balance',
    'whitespace-pre',
    'underline',
    'underline-offset-4',
    'list-disc',
    'type-ui',
    'md:type-field',
    'data-[active=true]:type-ui-strong',
  ])('allows colour, alignment, text flow, decoration and the semantic styles (%s)', (utility) => {
    expect(found(`<p className="${utility}">`)).toEqual([])
  })

  it('reads only class-like strings and code, not comments or text', () => {
    expect(found('// the title is text-sm and bold')).toEqual([])
    expect(found(' * italic, for emphasis')).toEqual([])
    expect(found('<p>Use uppercase sparingly</p>')).toEqual([])
  })

  it('accepts an exception only with a reason, on the line or the line above, and lists it', () => {
    const above = check('// typography-exception: the native date field cannot take a class\nconst s = { fontSize: 12 }', 'x.tsx')
    expect(above.violations).toEqual([])
    expect(above.exceptions).toEqual([{ line: 2, found: ['fontSize:'] }])
    expect(tsx('<p className="text-sm"> {/* typography-exception: */}').violations).toHaveLength(1)
  })

  it('separates a class from its variants', () => {
    expect(bannedUtilities('data-[state=open]:text-sm sm:flex')).toEqual(['data-[state=open]:text-sm'])
  })

  it('checks source files, not tests or test helpers', () => {
    const root = mkdtempSync(join(tmpdir(), 'typography-'))
    mkdirSync(join(root, 'test'))
    for (const name of ['a.tsx', 'b.ts', 'c.css', 'a.test.tsx', 'test/helper.tsx', 'types.d.ts', 'notes.md']) {
      writeFileSync(join(root, name), '')
    }
    expect(sourceFiles(root).map((file) => file.slice(root.length + 1)).sort()).toEqual(['a.tsx', 'b.ts', 'c.css'])
  })
})
