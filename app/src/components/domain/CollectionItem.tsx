// One collection, shown as a fanned bundle of files on a card: its icon, full name and how many documents it holds.
// It is given the collection; it fetches nothing, knows nothing of lists, and is not interactive yet.
import { documentCountLabel, type Collection } from '@yada/core'

import { FileStackIcon } from '@/components/ui/file-stack-icon'

interface Props {
  collection: Collection
}

export function CollectionItem({ collection }: Props) {
  return (
    // DocumentItem's card: the same boundary, padding (which reserves its actions' band), icon size and type.
    <div className="flex items-center gap-3 rounded-xl border border-input px-4 py-8">
      <FileStackIcon />
      <div className="min-w-0 flex-1">
        <p className="wrap-anywhere">{collection.name}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{documentCountLabel(collection.document_count)}</p>
      </div>
    </div>
  )
}
