// Naming and creating a collection, with the creation's immediate feedback. Reusable wherever collections are made:
// it has no heading and lists nothing. The creation itself is `onCreate`'s. The name rule is @yada/core's, which
// counts as the API does, so what this accepts the API accepts.
import { COLLECTION_NAME_MAX, collectionNameLength, collectionNameState } from '@yada/core'
import { Plus, X } from 'lucide-react'
import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'

import { ActionField, ActionFieldStatus, FieldFeedback, type Feedback } from '@/components/ui/action-field'
import { Button } from '@/components/ui/button'

const CREATED = 'Collection created successfully.'

/** The counter appears once a name is this long: near enough to the limit to matter. */
const COUNTER_FROM = 81

interface Props {
  /** Creates the collection; resolves once it exists, rejects with the reason it was not created. */
  onCreate: (name: string) => Promise<unknown>
  /** Called once the collection exists, in place of confirming it here: e.g. to close the panel the creator is in. */
  onCreated?: () => void
}

export function CollectionCreator({ onCreate, onCreated }: Props) {
  const [name, setName] = useState('')
  const [creating, setCreating] = useState(false)
  const [feedback, setFeedback] = useState<Feedback | null>(null)
  const field = useRef<HTMLTextAreaElement>(null)
  const createButton = useRef<HTMLButtonElement>(null)
  const submitting = useRef(false) // set at once, so a second Enter or click before the next render is ignored
  // Where keyboard focus goes once the control it was on is replaced: the field after Clear or a creation, Create
  // after a failure. Applied after the render that shows it.
  const refocus = useRef<'field' | 'create' | null>(null)
  const ids = useId()

  const length = collectionNameLength(name)
  const state = collectionNameState(name)
  const showCounter = length >= COUNTER_FROM

  // The text area grows with its text: as many lines as the name wraps to, never a scroll bar.
  useLayoutEffect(() => {
    const element = field.current
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${element.scrollHeight}px`
  }, [name])

  useEffect(() => {
    if (refocus.current === null || creating) return
    const target = refocus.current === 'field' ? field.current : createButton.current
    target?.focus()
    refocus.current = null
  })

  const submit = async () => {
    if (submitting.current || state !== 'valid') return
    submitting.current = true
    setCreating(true)
    setFeedback(null)
    try {
      await onCreate(name.trim())
      setName('')
      if (onCreated) return onCreated()
      refocus.current = 'field'
      setFeedback({ kind: 'success', message: CREATED })
    } catch (failure) {
      // The name stays, so it can be corrected, or the creation tried again.
      refocus.current = 'create'
      setFeedback({ kind: 'error', message: failure instanceof Error ? failure.message : String(failure) })
    } finally {
      submitting.current = false
      setCreating(false)
    }
  }

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== 'Enter' || event.nativeEvent.isComposing) return
    event.preventDefault() // a name is one line: Enter creates, it never adds a line break
    void submit()
  }

  return (
    <div className="w-full">
      <label htmlFor={`${ids}-name`} className="sr-only">
        Collection name
      </label>
      <ActionField
        busy={creating}
        actions={
          creating ? (
            <ActionFieldStatus>Creating…</ActionFieldStatus>
          ) : (
            (state === 'valid' || state === 'too-long') && (
              <>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label="Clear the name"
                  onClick={() => {
                    setName('')
                    setFeedback(null)
                    refocus.current = 'field'
                  }}
                >
                  <X aria-hidden />
                </Button>
                <Button ref={createButton} type="button" disabled={state !== 'valid'} onClick={submit}>
                  <Plus aria-hidden />
                  Create
                </Button>
              </>
            )
          )
        }
      >
        <textarea
          ref={field}
          id={`${ids}-name`}
          rows={1}
          value={name}
          readOnly={creating}
          placeholder="Enter a name for your collection…"
          aria-invalid={state === 'too-long'}
          aria-describedby={showCounter ? `${ids}-counter` : undefined}
          // Pasted line breaks become spaces: a name is one line, and nothing entered is dropped.
          onChange={(event) => {
            setName(event.target.value.replace(/\r\n|\r|\n/g, ' '))
            if (feedback?.kind === 'success') setFeedback(null)
          }}
          onKeyDown={onKeyDown}
          className="min-h-9 min-w-0 flex-1 resize-none overflow-hidden rounded-md bg-transparent py-1.5 pl-3 wrap-anywhere outline-none placeholder:text-muted-foreground"
        />
      </ActionField>
      {(feedback || showCounter) && (
        <div className="mt-2 flex items-start gap-4">
          {feedback && <FieldFeedback feedback={feedback} className="mt-0 flex-1" />}
          {showCounter && (
            <p id={`${ids}-counter`} aria-live="polite" className="ml-auto text-xs whitespace-nowrap text-muted-foreground">
              {length}/{COLLECTION_NAME_MAX}
              {length === COLLECTION_NAME_MAX && ' · limit reached'}
              {length > COLLECTION_NAME_MAX && ` · ${length - COLLECTION_NAME_MAX} over the limit`}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
