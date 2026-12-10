// Checks that typography is defined in one place: app/src/typography.css (docs/design/typography.md). Components
// declare what their text is with a semantic style (`type-*`); they never set a family, size, weight, style, line
// height, letter spacing, case or numeric feature themselves. Run by `pnpm lint` (so by `make app-check`).
//
// It fails on, in any source file under src/ but tests:
// - a Tailwind typography utility in a string (a class list), with or without variants (`md:text-sm`,
//   `data-[active=true]:font-medium`, `!font-bold`) and in its arbitrary forms (`text-[15px]`, `leading-[1.3]`,
//   `text-sm/6`, `[font-feature-settings:"tnum"]`);
// - a typography property in an inline style object (`fontSize: 12`);
// - in any CSS file but typography.css, a typography declaration, an `@font-face` or a typography utility applied.
// It allows colour (`text-muted-foreground`), alignment (`text-left`), text flow (`truncate`, `wrap-anywhere`,
// `text-balance`, `whitespace-pre`), decoration (`underline`) and list markers, and the `type-*` styles.
//
// An exception is a comment `typography-exception: <why>` on the line or the line above it; each one is listed, so it
// stays visible in review.
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const SIZES = '(?:2xs|xs|sm|base|lg|xl|[2-9]xl)'
const BANNED = [
  new RegExp(`^text-${SIZES}(?:/.+)?$`), // a size, or a size with a line height (text-sm/6)
  /^text-\[(?:length:|\d|\.\d|calc\(|clamp\(|min\(|max\(|var\(--text)/, // an arbitrary size
  /^font-(?:thin|extralight|light|normal|medium|semibold|bold|extrabold|black)$/, // a weight
  /^font-(?:sans|serif|mono|display|interface|reading)$/, // a family
  /^font-\[.+\]$/, // an arbitrary weight or family
  /^font-stretch-.+$/,
  /^leading-.+$/, // line height
  /^tracking-.+$/, // letter spacing
  /^(?:italic|not-italic)$/, // style
  /^(?:uppercase|lowercase|capitalize|normal-case)$/, // case
  /^(?:normal-nums|ordinal|slashed-zero|lining-nums|oldstyle-nums|proportional-nums|tabular-nums|diagonal-fractions|stacked-fractions)$/,
  /^\[(?:font|line-height|letter-spacing|text-transform)[\w-]*:.+\]$/, // an arbitrary property
]
const INLINE_STYLE =
  /\b(fontSize|fontWeight|fontFamily|fontStyle|fontStretch|fontVariant\w*|fontFeatureSettings|lineHeight|letterSpacing|textTransform)\s*:/
const CSS_DECLARATION =
  /(?:^|[\s;{])(font-family|font-size|font-weight|font-style|font-stretch|font-variant[\w-]*|font-feature-settings|line-height|letter-spacing|text-transform|font)\s*:|@font-face/
const EXCEPTION = /typography-exception:\s*[A-Za-z]/
const STRING = /(["'`])((?:\\.|(?!\1)[^\\])*)\1/g

/** A class without its variants (`md:`, `data-[x]:`) or importance (`!`). */
function utility(token) {
  let depth = 0
  let start = 0
  for (let index = 0; index < token.length; index++) {
    const char = token[index]
    if (char === '[') depth++
    else if (char === ']') depth--
    else if (char === ':' && depth === 0) start = index + 1
  }
  return token.slice(start).replace(/^!|!$/g, '')
}

/** The typography utilities among a class list's tokens. */
export function bannedUtilities(classes) {
  return classes
    .split(/\s+/)
    .map((token) => token.replace(/^[$({"'`]+|[)},"'`]+$/g, '')) // a class quoted inside a template literal
    .filter(Boolean)
    .filter((token) => {
      const base = utility(token)
      return !base.startsWith('type-') && BANNED.some((pattern) => pattern.test(base))
    })
}

function isComment(line) {
  const trimmed = line.trim()
  return trimmed.startsWith('//') || trimmed.startsWith('/*') || trimmed.startsWith('*')
}

/** The violations in one file's source: `{ line, found }` each; and the exceptions it declares. */
export function check(source, path) {
  const violations = []
  const exceptions = []
  const lines = source.split('\n')
  const css = path.endsWith('.css')
  const owner = path.endsWith('typography.css')
  lines.forEach((text, index) => {
    const line = index + 1
    const found = []
    if (css) {
      if (owner) return
      const declaration = text.match(CSS_DECLARATION)
      if (declaration && !text.trim().startsWith('/*') && !text.trim().startsWith('*')) found.push(declaration[0].trim())
      const apply = text.match(/@apply\s+([^;]+)/)
      if (apply) found.push(...bannedUtilities(apply[1]))
    } else {
      if (isComment(text)) return
      for (const match of text.matchAll(STRING)) found.push(...bannedUtilities(match[2]))
      const inline = text.match(INLINE_STYLE)
      if (inline) found.push(`${inline[1]}:`)
    }
    if (found.length === 0) return
    const excused = EXCEPTION.test(text) || (index > 0 && EXCEPTION.test(lines[index - 1]))
    if (excused) exceptions.push({ line, found })
    else violations.push({ line, found })
  })
  return { violations, exceptions }
}

/** The source files to check under a folder: .ts, .tsx and .css, tests and test helpers excluded. */
export function sourceFiles(folder) {
  const files = []
  for (const name of readdirSync(folder)) {
    const path = join(folder, name)
    if (statSync(path).isDirectory()) {
      if (name !== 'test' && name !== 'node_modules') files.push(...sourceFiles(path))
    } else if (/\.(tsx?|css)$/.test(name) && !/\.(test|spec)\.tsx?$/.test(name) && !name.endsWith('.d.ts')) {
      files.push(path)
    }
  }
  return files
}

/** Checks every source file under `root`; prints what it finds; returns the number of violations. */
export function main(root) {
  let count = 0
  const excused = []
  for (const file of sourceFiles(root)) {
    const { violations, exceptions } = check(readFileSync(file, 'utf8'), file)
    const name = relative(process.cwd(), file).split(sep).join('/')
    for (const { line, found } of violations) {
      count++
      console.error(`${name}:${line}: ${found.join(', ')}: use a semantic style (type-*) from src/typography.css`)
    }
    for (const { line, found } of exceptions) excused.push(`${name}:${line}: ${found.join(', ')}`)
  }
  if (excused.length > 0) console.log(`Typography exceptions (${excused.length}):\n  ${excused.join('\n  ')}`)
  if (count > 0) console.error(`${count} typography definition(s) outside src/typography.css.`)
  else console.log('Typography: every definition is in src/typography.css.')
  return count
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const root = join(fileURLToPath(new URL('.', import.meta.url)), '..', 'src')
  process.exit(main(root) > 0 ? 1 : 0)
}
