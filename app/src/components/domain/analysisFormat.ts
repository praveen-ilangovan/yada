// How the analysis details' times, durations, counts and pages are written: in the reader's locale, the same in each
// of the analysis panel's sections.

const NUMBER = new Intl.NumberFormat()
const DATE_TIME = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'medium' })
const TIME = new Intl.DateTimeFormat(undefined, { timeStyle: 'medium' })
const DAY = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

/** `value`, grouped in thousands. */
export function count(value: number): string {
  return NUMBER.format(value)
}

/** `value` of `one` (`many`: its plural, `one` with an s by default), e.g. "1 step", "1,204 steps". */
export function counted(value: number, one: string, many = `${one}s`): string {
  return `${count(value)} ${value === 1 ? one : many}`
}

/** When `at` was, with its date. */
export function dateTime(at: string): string {
  return DATE_TIME.format(new Date(at))
}

/** When `at` was: its time, and its date too when it is not the day of `previous` (or there is no `previous`). */
export function timeSince(at: string, previous?: string): string {
  const day = DAY.format(new Date(at))
  return previous !== undefined && DAY.format(new Date(previous)) === day ? TIME.format(new Date(at)) : dateTime(at)
}

/** `seconds` as a duration, to the second under an hour, to the minute under a day, then to the hour. */
export function duration(seconds: number): string {
  const s = Math.round(seconds)
  if (s < 60) return `${s} s`
  if (s < 3600) return `${Math.floor(s / 60)} min ${s % 60} s`
  const minutes = Math.floor(s / 60)
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} h ${minutes % 60} min`
  const hours = Math.floor(minutes / 60)
  return `${Math.floor(hours / 24)} d ${hours % 24} h`
}

/** Pages `pages` (from 1), as a range: "p. 4", "p. 7–9"; nothing for none. */
export function pageRange(pages: readonly number[] | null): string | null {
  if (!pages || pages.length === 0) return null
  const first = pages[0]
  const last = pages.at(-1)
  return `p. ${first === last ? first : `${first}–${last}`}`
}

/** Where a source's content is, in a line: its key, its pages and its section, where it has them ("[S6] · p. 642 ·
 * Chapter XII"). */
export function sourceCaption(source: { key: string; pages: readonly number[]; section: string | null }): string {
  return [`[${source.key}]`, pageRange(source.pages), source.section].filter(Boolean).join(' · ')
}

/** `seconds` as a running clock: "00:38", "12:04", "1:02:09". */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const two = (n: number) => String(n).padStart(2, '0')
  const hours = Math.floor(s / 3600)
  const rest = `${two(Math.floor((s % 3600) / 60))}:${two(s % 60)}`
  return hours > 0 ? `${hours}:${rest}` : rest
}
