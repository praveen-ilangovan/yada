// Markdown, rendered by react-markdown with GitHub-flavoured Markdown (tables, task lists, strikethrough), styled from
// the design tokens: the same everywhere it is shown (a Markdown document, an answer). Its typography is the caller's
// container's (`type-reading`, which styles the headings, table headers, code and image placeholders within it); this
// map gives the elements their spacing, borders and behaviour only. Raw HTML is shown as text, never
// run. Images are not loaded: an image's address would point at the web or at files YADA does not have, so its
// description is shown in its place. A link opens only if followed, in a new tab. It knows nothing of where the text
// came from. Given ranges of source lines (`highlightLines`), it marks the outermost elements that lie wholly within
// one of them (`data-evidence`), by where each element was written in the text (the Markdown tree's positions): what
// marks look like, and what is done with them, is the caller's business.
import { useMemo } from 'react'
import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'

interface Props {
  children: string
  /** Ranges of source lines (1-based, first and last inclusive) whose elements are marked. */
  highlightLines?: readonly (readonly number[])[]
  /** Text that must not break across lines (outside code): each match is kept on one line. */
  keepTogether?: RegExp
}

export function MarkdownContent({ children, highlightLines, keepTogether }: Props) {
  const rehypePlugins = useMemo(
    () => [
      ...(highlightLines && highlightLines.length > 0 ? [markLines(highlightLines)] : []),
      ...(keepTogether ? [unbroken(keepTogether)] : []),
    ],
    [highlightLines, keepTogether],
  )
  return (
    <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={rehypePlugins} components={COMPONENTS}>
      {children}
    </Markdown>
  )
}

/** The parts of the HTML tree (hast) marking reads and writes. */
interface Node {
  type: string
  tagName?: string
  value?: string
  properties?: Record<string, unknown>
  position?: { start: { line: number }; end: { line: number } }
  children?: Node[]
}

/** A rehype plugin marking each outermost element written wholly within one of `ranges` as `data-evidence`. */
function markLines(ranges: readonly (readonly number[])[]) {
  const within = ({ start, end }: NonNullable<Node['position']>) =>
    ranges.some(([first, last]) => start.line >= first && end.line <= last)
  const mark = (node: Node): void => {
    for (const child of node.children ?? []) {
      if (child.type === 'element' && child.position && within(child.position)) {
        child.properties = { ...child.properties, dataEvidence: '' }
      } else {
        mark(child)
      }
    }
  }
  return () => mark
}

/** A rehype plugin wrapping each match of `pattern` in text outside code in a span that does not break. */
function unbroken(pattern: RegExp) {
  const global = new RegExp(pattern.source, pattern.flags.includes('g') ? pattern.flags : `${pattern.flags}g`)
  const split = (value: string): Node[] => {
    const parts: Node[] = []
    let last = 0
    for (const match of value.matchAll(global)) {
      const start = match.index
      if (start > last) parts.push({ type: 'text', value: value.slice(last, start) })
      parts.push({
        type: 'element',
        tagName: 'span',
        properties: { className: ['whitespace-nowrap'] },
        children: [{ type: 'text', value: match[0] }],
      })
      last = start + match[0].length
    }
    if (last < value.length) parts.push({ type: 'text', value: value.slice(last) })
    return parts
  }
  const visit = (node: Node): void => {
    if (node.tagName === 'code' || node.tagName === 'pre') return
    node.children = node.children?.flatMap((child) => {
      if (child.type === 'text') return split(child.value ?? '')
      visit(child)
      return [child]
    })
  }
  return () => visit
}

/** The elements Markdown produces, styled from the design tokens (the base styles reset them). */
const COMPONENTS: Components = {
  h1: (props) => <h1 className="mt-8 mb-4 first:mt-0" {...strip(props)} />,
  h2: (props) => <h2 className="mt-8 mb-3 first:mt-0" {...strip(props)} />,
  h3: (props) => <h3 className="mt-6 mb-2 first:mt-0" {...strip(props)} />,
  h4: (props) => <h4 className="mt-6 mb-2 first:mt-0" {...strip(props)} />,
  h5: (props) => <h5 className="mt-4 mb-2 first:mt-0" {...strip(props)} />,
  h6: (props) => <h6 className="mt-4 mb-2 text-muted-foreground first:mt-0" {...strip(props)} />,
  p: (props) => <p className="my-3" {...strip(props)} />,
  ul: (props) => <ul className="my-3 list-disc pl-6" {...strip(props)} />,
  ol: (props) => <ol className="my-3 list-decimal pl-6" {...strip(props)} />,
  li: (props) => <li className="my-1" {...strip(props)} />,
  blockquote: (props) => (
    <blockquote className="my-4 border-l-4 border-border pl-4 text-muted-foreground" {...strip(props)} />
  ),
  hr: (props) => <hr className="my-6 border-border" {...strip(props)} />,
  a: ({ node: _node, ...props }) => (
    <a className="underline underline-offset-4" target="_blank" rel="noopener noreferrer nofollow" {...props} />
  ),
  // Inline code; a block's code sits in a `pre`, which styles it.
  code: (props) => <code className="rounded-sm bg-muted px-1 py-0.5" {...strip(props)} />,
  pre: (props) => (
    <pre
      className="my-4 overflow-x-auto rounded-md bg-muted p-4 *:bg-transparent *:p-0"
      {...strip(props)}
    />
  ),
  table: (props) => (
    <div className="my-4 overflow-x-auto">
      <table className="border-collapse" {...strip(props)} />
    </div>
  ),
  th: (props) => <th className="border border-border px-3 py-1.5 text-left" {...strip(props)} />,
  td: (props) => <td className="border border-border px-3 py-1.5" {...strip(props)} />,
  img: ({ alt, src }) => (
    <span data-markdown-image className="rounded-sm border border-dashed border-border px-1.5 py-0.5 text-muted-foreground">
      Image: {alt || src || 'without a description'}
    </span>
  ),
}

/** The element's own props, without react-markdown's `node` (which is not a DOM attribute). */
function strip<T extends { node?: unknown }>({ node: _node, ...props }: T): Omit<T, 'node'> {
  return props
}
