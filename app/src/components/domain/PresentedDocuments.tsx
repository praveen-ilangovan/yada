// How much of each document had its content presented to the model during a turn's analysis, measured in content
// blocks (every block but headings) against the document as stored now: four counts, kept apart and never combined
// into one figure (in full, in part, not presented, unavailable), each shown as a segmented bar with its exact counts
// (BlockCoverage). Each document expands to its top-level sections with content presented, and on request to all of
// them. It observes what was presented, not what the model made of it, nor how good the analysis was. Given the
// documents presented; it fetches nothing.
import type { PresentedDocument } from '@yada/core'
import { ChevronRight } from 'lucide-react'
import { useState } from 'react'

import { BlockCoverage, BlockCoverageLegend } from '@/components/domain/BlockCoverage'
import { counted, pageRange } from '@/components/domain/analysisFormat'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { FileTypeBadge } from '@/components/ui/file-type-badge'

interface Props {
  documents: PresentedDocument[]
}

/** What a heading that cannot be told is called. */
const UNKNOWN_HEADING = '(heading unavailable)'

export function PresentedDocuments({ documents }: Props) {
  return (
    <div className="flex flex-col gap-4 type-ui type-numeric">
      <p className="text-muted-foreground">
        Content blocks (paragraphs, list items, tables and the like) presented to the model during this analysis.
        Presented does not mean the model read or relied on it.
      </p>
      {documents.length === 0 ? (
        <p className="text-muted-foreground">No document content was presented.</p>
      ) : (
        <>
          <BlockCoverageLegend />
          <ul className="flex flex-col gap-4">
            {documents.map((document) => (
              <li key={document.document_id}>
                <DocumentCoverage document={document} />
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

/** A document's badge and name, or that it is gone. */
function DocumentName({ document }: { document: PresentedDocument }) {
  if (document.document_name === null) return <span className="type-ui-strong">No longer available</span>
  const type = document.document_file_type
  return (
    <span className="flex min-w-0 items-baseline gap-2">
      {type && <FileTypeBadge label={type.toUpperCase()} className="self-center" />}
      <span className="min-w-0 type-technical wrap-anywhere">{document.document_name}</span>
    </span>
  )
}

/** One document: its name and coverage, expanding to its sections'. */
function DocumentCoverage({ document }: { document: PresentedDocument }) {
  const [all, setAll] = useState(false)
  const name = document.document_name ?? 'No longer available'
  if (document.blocks === null) {
    return (
      <div className="flex flex-col gap-1 pl-5.5">
        <DocumentName document={document} />
        <p className="text-muted-foreground">Cannot be measured now: it has been deleted or processed again since.</p>
      </div>
    )
  }
  const presented = document.sections.filter(({ blocks }) => blocks.presented_in_full + blocks.presented_in_part > 0)
  const shown = all ? document.sections : presented
  return (
    <Collapsible>
      <CollapsibleTrigger className="group flex w-full items-start gap-1.5 rounded-sm text-left focus-visible:outline-1 focus-visible:outline-offset-4">
        <ChevronRight
          aria-hidden
          className="mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform group-data-[state=open]:rotate-90 motion-reduce:transition-none"
        />
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <DocumentName document={document} />
          <BlockCoverage blocks={document.blocks} />
        </span>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <div className="mt-3 flex flex-col gap-3 pl-5.5">
          {shown.length === 0 ? (
            <p className="text-muted-foreground">No section had content presented.</p>
          ) : (
            <ul aria-label={`Sections of ${name}`} className="flex flex-col gap-3">
              {shown.map((section, index) => (
                <li key={index} className="flex flex-col gap-1.5">
                  <p className="wrap-anywhere">
                    {section.heading ?? UNKNOWN_HEADING}
                    {pageRange(section.pages) && (
                      <span className="text-muted-foreground"> · {pageRange(section.pages)}</span>
                    )}
                  </p>
                  <BlockCoverage blocks={section.blocks} />
                </li>
              ))}
            </ul>
          )}
          {document.sections.length > presented.length && (
            <Button variant="link" size="sm" className="h-auto self-start p-0 text-muted-foreground" onClick={() => setAll(!all)}>
              {all ? 'Show only sections with content presented' : `Show all ${counted(document.sections.length, 'section')}`}
            </Button>
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
}
