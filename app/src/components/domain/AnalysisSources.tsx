// What a turn's answer cites, and how its citations check out: whether each citation refers to a passage that was
// presented (which says nothing of whether the answer is correct), with the warnings, which name the citations that did
// not resolve; then its sources, grouped by document (in the order the answer first cites them), and in each by
// section: the most specific heading, its full path on request (a button, so a touch reaches it too), then that
// section's citations, each a button that opens it in the evidence viewer (its key, its pages; whether it was
// presented for an earlier question). A source is a citation that resolved when the answer was given: its key named a
// passage presented in this session. Those whose document is no longer stored come last, by key only. Citations that
// did not resolve are never listed as sources. Given the details; it reports which source is to be opened, and fetches
// nothing.
import { pathHeadings, sourcesByDocument, type SourceDetail, type TurnDetails } from '@yada/core'
import { Check, CircleMinus, ListTree, TriangleAlert } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { pageRange } from '@/components/domain/analysisFormat'
import { Button } from '@/components/ui/button'
import { FileTypeBadge } from '@/components/ui/file-type-badge'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

interface Props {
  details: TurnDetails
  onOpenSource: (source: SourceDetail) => void
}

const VALIDATION: Record<'valid' | 'partially_valid' | 'unverifiable', { text: string; icon: ReactNode }> = {
  valid: { text: 'All citations resolved', icon: <Check aria-hidden /> },
  partially_valid: {
    text: 'Some citations do not refer to a passage that was presented.',
    icon: <TriangleAlert aria-hidden />,
  },
  unverifiable: {
    text: 'No citation refers to a passage that was presented, or the answer cites none.',
    icon: <CircleMinus aria-hidden />,
  },
}

export function AnalysisSources({ details, onOpenSource }: Props) {
  const groups = sourcesByDocument(details.sources)
  return (
    <div className="flex flex-col gap-6 type-ui type-numeric">
      <div className="flex flex-col gap-2">
        {details.validation ? (
          <>
            <p className="flex items-start gap-2 [&>svg]:mt-0.5 [&>svg]:size-4 [&>svg]:shrink-0">
              {VALIDATION[details.validation].icon}
              {VALIDATION[details.validation].text}
            </p>
            {details.warnings.length > 0 && (
              <ul aria-label="Warnings" className="flex flex-col gap-1">
                {details.warnings.map((warning) => (
                  <li key={warning} className="flex items-start gap-2 text-muted-foreground">
                    <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
                    {warning}
                  </li>
                ))}
              </ul>
            )}
            <p className="text-muted-foreground">
              Citation validation confirms that referenced evidence was presented to the model, not that the answer is
              correct.
            </p>
          </>
        ) : (
          <p className="text-muted-foreground">There is no answer, so no citations to check.</p>
        )}
      </div>
      {groups.length > 0 && (
        <div className="flex flex-col gap-4">
          <p className="text-muted-foreground">
            The citations that resolved to a passage presented in this session. Those that did not are not sources: the
            warnings name them.
          </p>
          <ul aria-label="Sources" className="flex flex-col gap-5">
            {groups.map((group) =>
              group.documentId === null ? (
                <li key="unavailable" className="flex flex-col gap-1.5">
                  <p className="type-ui-strong">No longer stored</p>
                  <p className="text-muted-foreground">
                    Resolved when the answer was given; their documents have since been deleted.
                  </p>
                  <ul aria-label="Sources no longer stored" className="flex flex-wrap gap-1.5">
                    {group.sources.map((source) => (
                      <li key={source.key} className="px-2 py-0.5 type-technical text-muted-foreground">
                        {source.key}
                      </li>
                    ))}
                  </ul>
                </li>
              ) : (
                <li key={group.documentId} className="flex flex-col gap-3">
                  <p className="flex min-w-0 items-baseline gap-2">
                    {group.sources[0].document_file_type && (
                      <FileTypeBadge label={group.sources[0].document_file_type.toUpperCase()} className="self-center" />
                    )}
                    <span className="min-w-0 type-technical wrap-anywhere">{group.documentName}</span>
                  </p>
                  <ul aria-label={`Sources from ${group.documentName}`} className="flex flex-col gap-3 pl-2">
                    {bySection(group.sources).map((section) => (
                      <SectionSources key={section.key} path={section.path} sources={section.sources} onOpenSource={onOpenSource} />
                    ))}
                  </ul>
                </li>
              ),
            )}
          </ul>
        </div>
      )}
    </div>
  )
}

/** A document's sources by section (the API's structured path, by its sections' identities), each section where it
 * is first cited, its sources in citation order. */
function bySection(sources: SourceDetail[]): { key: string; path: string[]; sources: SourceDetail[] }[] {
  const sections = new Map<string, { key: string; path: string[]; sources: SourceDetail[] }>()
  for (const source of sources) {
    const path = source.section_path ?? []
    const key = path.map((section) => section.block_id).join('/')
    const section = sections.get(key)
    if (section) section.sources.push(source)
    else sections.set(key, { key, path: pathHeadings(path), sources: [source] })
  }
  return [...sections.values()]
}

/** A section's heading, its full path on request, and its sources. */
function SectionSources({
  path,
  sources,
  onOpenSource,
}: {
  path: string[]
  sources: SourceDetail[]
  onOpenSource: (source: SourceDetail) => void
}) {
  const [showPath, setShowPath] = useState(false)
  const heading = path.at(-1) ?? null
  const ancestors = path.slice(0, -1)
  return (
    <li className="flex flex-col gap-1.5 border-l border-border pl-3">
      <div className="flex min-w-0 items-start gap-1">
        <p className={heading ? 'min-w-0 wrap-anywhere' : 'text-muted-foreground'}>{heading ?? 'No section'}</p>
        {ancestors.length > 0 && (
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="icon-xs"
                aria-label={showPath ? 'Hide the full section path' : 'Show the full section path'}
                aria-expanded={showPath}
                onClick={() => setShowPath(!showPath)}
                className="-my-0.5 shrink-0 text-muted-foreground hover:text-foreground aria-expanded:bg-muted"
              >
                <ListTree aria-hidden />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="bottom">{showPath ? 'Hide the full path' : 'Show the full path'}</TooltipContent>
          </Tooltip>
        )}
      </div>
      {showPath && (
        <p className="type-meta wrap-anywhere text-muted-foreground">
          <span className="sr-only">Path: </span>
          {path.join(' › ')}
        </p>
      )}
      <ul aria-label={`Citations in ${heading ?? 'no section'}`} className="flex flex-wrap gap-1.5">
        {sources.map((source) => (
          <li key={source.key}>
            <Citation source={source} heading={heading} onOpen={() => onOpenSource(source)} />
          </li>
        ))}
      </ul>
    </li>
  )
}

/** A source of a stored document, as a button that opens it in the evidence viewer: its key, its pages, and whether it
 * was presented for an earlier question rather than during this analysis. */
function Citation({ source, heading, onOpen }: { source: SourceDetail; heading: string | null; onOpen: () => void }) {
  const pages = pageRange(source.pages)
  return (
    <button
      type="button"
      onClick={onOpen}
      className="inline-flex items-baseline gap-1.5 rounded-md bg-muted/60 px-2 py-0.5 text-left outline-none transition-colors hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring"
    >
      <span className="type-technical">{source.key}</span>
      {pages && (
        <>
          {' '}
          <span className="type-meta text-muted-foreground">{pages}</span>
        </>
      )}
      {source.presented_in_turn === false && (
        <>
          {' '}
          <span className="type-meta text-muted-foreground">· from an earlier question</span>
        </>
      )}
      {heading && <span className="sr-only">, {heading}</span>}
    </button>
  )
}
