// What a turn's answer cites, and how its citations check out: whether each citation refers to a passage that was
// presented (which says nothing of whether the answer is correct), with the warnings; then its sources in the order the
// answer cites them, each a compact reference to where its content is (document · key · pages · section), and whether
// it was presented during this turn's analysis (an answer can cite a passage presented for an earlier question). A
// source whose document is no longer stored says so. Given the details; it fetches nothing.
import type { SourceDetail, TurnDetails } from '@yada/core'

import { pageRange } from '@/components/domain/analysisFormat'

interface Props {
  details: TurnDetails
}

const VALIDATION: Record<'valid' | 'partially_valid' | 'unverifiable', string> = {
  valid: 'Every citation refers to a passage that was presented.',
  partially_valid: 'Some citations do not refer to a passage that was presented.',
  unverifiable: 'No citation refers to a passage that was presented, or the answer cites none.',
}

export function AnalysisSources({ details }: Props) {
  return (
    <div className="flex flex-col gap-6 text-sm">
      <div className="flex flex-col gap-2">
        <h4 className="font-medium">Citations</h4>
        {details.validation ? (
          <>
            <p>{VALIDATION[details.validation]}</p>
            {details.warnings.length > 0 && (
              <ul className="list-disc pl-5 text-muted-foreground">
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
      {details.sources.length > 0 && (
        <div className="flex flex-col gap-2">
          <h4 className="font-medium">Sources</h4>
          <ul aria-label="Sources" className="flex flex-col gap-1.5">
            {details.sources.map((source) => (
              <li key={source.key} className="wrap-anywhere">
                <SourceReference source={source} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

/** One source, on one line: its document (or that it is no longer stored), key, pages and section. */
function SourceReference({ source }: { source: SourceDetail }) {
  const where = [`[${source.key}]`, pageRange(source.pages), source.section].filter(Boolean).join(' · ')
  return (
    <>
      {source.available && source.document_name ? (
        <span>{source.document_name}</span>
      ) : (
        <span className="text-muted-foreground">No longer available</span>
      )}
      <span className="text-muted-foreground"> · </span>
      <span>{where}</span>
      {source.presented_in_turn === false && (
        <span className="text-muted-foreground"> · not presented during this analysis</span>
      )}
    </>
  )
}
