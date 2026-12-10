// What a turn's answer cites, and how its citations check out: whether each citation refers to a passage that was
// presented (which says nothing of whether the answer is correct), with the warnings, which name the citations that did
// not resolve; then its sources, grouped by document (in the order the answer first cites them) and, in each, in
// citation order. A source is a citation that resolved when the answer was given: its key named a passage presented in
// this session, during this analysis or for an earlier question (said so). Each opens in the evidence viewer, unless
// its document is no longer stored (those come last, by key only). Citations that did not resolve are never listed as
// sources. Given the details; it reports which source is to be opened, and fetches nothing.
import { sourcesByDocument, type SourceDetail, type TurnDetails } from '@yada/core'

import { sourceCaption } from '@/components/domain/analysisFormat'

interface Props {
  details: TurnDetails
  onOpenSource: (source: SourceDetail) => void
}

const VALIDATION: Record<'valid' | 'partially_valid' | 'unverifiable', string> = {
  valid: 'Every citation refers to a passage that was presented.',
  partially_valid: 'Some citations do not refer to a passage that was presented.',
  unverifiable: 'No citation refers to a passage that was presented, or the answer cites none.',
}

export function AnalysisSources({ details, onOpenSource }: Props) {
  const groups = sourcesByDocument(details.sources)
  return (
    <div className="flex flex-col gap-6 type-ui type-numeric">
      <div className="flex flex-col gap-2">
        <h4 className="type-ui-strong">Citations</h4>
        {details.validation ? (
          <>
            <p>{VALIDATION[details.validation]}</p>
            {details.warnings.length > 0 && (
              <ul aria-label="Warnings" className="list-disc pl-5 text-muted-foreground">
                {details.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            )}
            <p className="text-muted-foreground">
              This checks only what each citation refers to; it does not establish whether the answer is correct.
            </p>
          </>
        ) : (
          <p className="text-muted-foreground">There is no answer, so no citations to check.</p>
        )}
      </div>
      {groups.length > 0 && (
        <div className="flex flex-col gap-2">
          <h4 className="type-ui-strong">Sources</h4>
          <p className="text-muted-foreground">
            The citations that resolved when the answer was given, each to a passage presented in this session.
            Citations that did not resolve are not sources: the warnings name them.
          </p>
          <ul aria-label="Sources" className="flex flex-col gap-3">
            {groups.map((group) => {
              const name = group.documentName ?? 'No longer stored'
              return (
                <li key={group.documentId ?? 'unavailable'} className="flex flex-col gap-1">
                  <p className={group.documentId === null ? 'text-muted-foreground' : 'type-identifier wrap-anywhere'}>{name}</p>
                  {group.documentId === null && (
                    <p className="text-muted-foreground">
                      Resolved when the answer was given; their documents have since been deleted.
                    </p>
                  )}
                  <ul aria-label={`Sources from ${name}`} className="flex flex-col gap-1">
                    {group.sources.map((source) => (
                      <li key={source.key} className="wrap-anywhere">
                        {group.documentId === null ? (
                          <span className="text-muted-foreground">[{source.key}]</span>
                        ) : (
                          <SourceReference source={source} onOpen={() => onOpenSource(source)} />
                        )}
                      </li>
                    ))}
                  </ul>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </div>
  )
}

/** One source of a stored document: its key, pages and section, a button that opens it in the evidence viewer; and,
 * when it was presented for an earlier question rather than during this analysis, that. */
function SourceReference({ source, onOpen }: { source: SourceDetail; onOpen: () => void }) {
  return (
    <>
      <button
        type="button"
        onClick={onOpen}
        className="rounded-sm text-left underline-offset-4 hover:underline focus-visible:outline-1 focus-visible:outline-offset-2"
      >
        {sourceCaption(source)}
      </button>
      {source.presented_in_turn === false && (
        <span className="text-muted-foreground"> · presented for an earlier question</span>
      )}
    </>
  )
}
