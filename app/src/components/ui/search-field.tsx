// A search field: the ActionField surface with a search icon, the text, and a button that clears it. It shows what it
// is given and reports what is typed; what is searched, and when, belong to the component using it. While `busy` (a
// search under way), the icon turns.
import { LoaderCircle, Search, X } from 'lucide-react'
import { useId, useRef } from 'react'

import { ActionField } from '@/components/ui/action-field'
import { Button } from '@/components/ui/button'

interface Props {
  /** What is searched, for assistive technology, e.g. "Search documents". */
  label: string
  placeholder: string
  value: string
  onChange: (value: string) => void
  busy?: boolean
}

export function SearchField({ label, placeholder, value, onChange, busy = false }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const id = useId()

  return (
    <ActionField
      busy={busy}
      actions={
        value !== '' && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Clear the search"
            onClick={() => {
              onChange('')
              input.current?.focus()
            }}
          >
            <X aria-hidden />
          </Button>
        )
      }
    >
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      {busy ? (
        <LoaderCircle
          aria-hidden
          className="ml-3 size-4 shrink-0 animate-spin text-muted-foreground motion-reduce:animate-none"
        />
      ) : (
        <Search aria-hidden className="ml-3 size-4 shrink-0 text-muted-foreground" />
      )}
      <input
        ref={input}
        id={id}
        type="search"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        // The browser's own clear button is replaced by ours.
        className="min-h-9 min-w-0 flex-1 bg-transparent type-field outline-none placeholder:text-muted-foreground [&::-webkit-search-cancel-button]:appearance-none"
      />
    </ActionField>
  )
}
