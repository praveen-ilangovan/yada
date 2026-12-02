// The collections, or those with a given name, as an infinite list read through the query cache. Never polled: they
// change only through the app's own actions, whose invalidation policies (data/invalidation.ts) read them again.
// Creating and changing collections is in useCollectionMutations.
import { DEFAULT_PAGE_SIZE, listCollections, type Collection, type NameFilter } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { listState, nextOffset, type ListState } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

export function useCollections(filters: NameFilter = {}, limit: number = DEFAULT_PAGE_SIZE): ListState<Collection> {
  return listState(
    useInfiniteQuery({
      queryKey: queryKeys.collections.list(filters),
      queryFn: ({ pageParam }) => listCollections(client, { ...filters, offset: pageParam, limit }),
      initialPageParam: 0,
      getNextPageParam: nextOffset,
      // A new search starts from the first page; until it is read, the last results stay on screen.
      placeholderData: keepPreviousData,
    }),
  )
}
