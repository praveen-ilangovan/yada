import type { Collection } from '@yada/core'

import { CollectionItem } from '@/components/domain/CollectionItem'

interface Props {
  collections: Collection[]
}

// CollectionItems in the same responsive grid as DocumentList, for reviewing the component; the Library's own
// design is still to come. The columns follow the list's own width: two when it is at least 36rem wide.
export function CollectionList({ collections }: Props) {
  if (collections.length === 0) return <p>No collections yet.</p>

  return (
    <div className="@container">
      <ul className="grid gap-3 @xl:grid-cols-2">
        {collections.map((collection) => (
          <li key={collection.id} className="grid min-w-0">
            <CollectionItem collection={collection} />
          </li>
        ))}
      </ul>
    </div>
  )
}
