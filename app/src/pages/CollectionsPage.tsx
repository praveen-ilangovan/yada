// All Collections (`/collections`). In the navbar's context, the way back (Library) and the view's title. Below, how
// many collections there are on the left and a search by name (`?q=`) revealed from the icon on the right (the
// Library's section, LibrarySection), then every collection in the Library's layout, each previewing its first
// documents and opening in its panel (CollectionPanel), loaded as the list is scrolled. It reads them (useCollections:
// the same list the Library's preview shows, or the matching ones while searching; useCollectionPreviews).
import { Search } from 'lucide-react'
import { useRef, useState } from 'react'

import { CollectionList } from '@/components/composite/CollectionList'
import { LibrarySection } from '@/components/composite/LibrarySection'
import { NavbarContext } from '@/components/composite/NavbarContext'
import { focusCollectionOpener } from '@/components/domain/collectionPanelTargets'
import { Page } from '@/components/ui/page'
import { SearchField } from '@/components/ui/search-field'
import { useCollectionPreviews } from '@/hooks/useCollectionPreviews'
import { useCollections } from '@/hooks/useCollections'
import { useUrlSearch } from '@/hooks/useUrlSearch'
import { Breadcrumb } from '@/pages/Breadcrumb'
import { CollectionPanel } from '@/pages/CollectionPanel'
import { cn } from 'cn'

export function CollectionsPage() {
  const { q, searching, name, field: searchText } = useUrlSearch()
  const { items: collections, total, hasMore, loadingMore, loadMore, loadError, outdated } = useCollections({ name })
  const previews = useCollectionPreviews(collections ?? [])
  // The collection open in its panel, by ID: shown as the list has it, so it follows renames and closes if it goes.
  const [opened, setOpened] = useState<string | null>(null)
  // The last one opened: where focus returns as the panel closes (by then, none is open).
  const lastOpened = useRef<string | null>(null)
  const openedCollection = collections?.find((collection) => collection.id === opened)
  // Until a new search is applied and read, the collections shown are dimmed.
  const updating = searchText.pending || outdated

  return (
    <Page>
      <CollectionPanel
        collection={openedCollection ?? null}
        onClose={() => setOpened(null)}
        onReturnFocus={() => focusCollectionOpener(lastOpened.current)}
      />
      <NavbarContext>
        <Breadcrumb steps={[{ label: 'Library', to: '/' }]} heading>
          Collections
        </Breadcrumb>
      </NavbarContext>
      {/* The view's title (in the navbar) already says what these are: the section's own heading is for assistive
          technology, and how many there are stands beside the search. */}
      <LibrarySection
        title="Collections"
        titleHidden
        summary={
          collections !== null && (
            <p className="type-ui text-muted-foreground type-numeric">
              {searching ? `${total} matching “${q}”` : `${total} ${total === 1 ? 'collection' : 'collections'}`}
            </p>
          )
        }
        count={collections !== null ? total : undefined}
        actions={[
          {
            // Open when the view opens with a search; closing it clears the search.
            label: 'Search',
            icon: Search,
            iconOnlyWhenNarrow: true,
            defaultOpen: searching,
            onClose: searchText.clear,
            panel: () => (
              <SearchField
                label="Search collections"
                placeholder="Search collections by name…"
                value={searchText.text}
                onChange={searchText.change}
                busy={updating}
              />
            ),
          },
        ]}
      >
        <div
          aria-busy={updating}
          className={cn('transition-opacity motion-reduce:transition-none', updating && 'opacity-50')}
        >
          {loadError && <p role="alert" className="type-ui">Cannot read the collections: {loadError}</p>}
          {collections === null ? (
            !loadError && <p className="type-ui">Loading…</p>
          ) : collections.length === 0 && searching ? (
            <p className="type-ui">No collections match “{q}”.</p>
          ) : (
            <CollectionList
              collections={collections}
              previews={previews}
              onOpen={(collection) => {
                lastOpened.current = collection.id
                setOpened(collection.id)
              }}
              selectedId={opened}
              hasMore={hasMore}
              loadingMore={loadingMore}
              onLoadMore={loadMore}
            />
          )}
        </div>
      </LibrarySection>
    </Page>
  )
}
