// A collection's name, entered and submitted: to create a collection, or to rename one (starting from its name), with
// the submission's immediate feedback. It has no heading and lists nothing; what is done with the name is `onSubmit`'s.
// The name rule is @yada/core's, which counts as the API does, so what this accepts the API accepts.
import { COLLECTION_NAME_MAX, collectionNameLength, collectionNameState, errorMessage } from '@yada/core'
import { Plus, X, type LucideIcon } from 'lucide-react'
import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'

import { ActionField, ActionFieldStatus, FieldFeedback, type Feedback } from '@/components/ui/action-field'
import { Button } from '@/components/ui/button'

const CREATED = 'Collection created successfully.'

/** The counter appears once a name is this long: near enough to the limit to matter. */
const COUNTER_FROM = 81

interface Props {
  /** The name to start from (renaming); empty by default (creating). */
  initialName?: string
  /** The submit action, and what is shown while it runs. */
  submitLabel?: string
  submitIcon?: LucideIcon
  busyLabel?: string
  /** Submits the name; resolves once done, rejects with the reason it was not. */
  onSubmit: (name: string) => Promise<unknown>
  /** Called once done, in place of confirming it here: e.g. to close the panel the form is in. */
  onDone?: () => void
  /**
   * Called to give up (e.g. renaming), by Escape in the field or by ✕, which is then always shown and no longer clears
   * the name. Without it, Escape does nothing here and ✕ clears the name.
   */
  onCancel?: () => void
  /** Focus the field and select its text when the form appears (e.g. to rename, typing replaces the name). */
  selectOnOpen?: boolean
}

export function CollectionNameForm({
  initialName = '',
  submitLabel = 'Create',
  submitIcon: SubmitIcon = Plus,
  busyLabel = 'Creating…',
  onSubmit,
  onDone,
  onCancel,
  selectOnOpen = false,
}: Props) {
  const [name, setName] = useState(initialName)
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
  // Submitting the name it started from would change nothing (renaming): it is not offered.
  const unchanged = initialName !== '' && name.trim() === initialName.trim()
  const submittable = state === 'valid' && !unchanged
  const showCounter = length >= COUNTER_FROM

  // The text area grows with its text: as many lines as the name wraps to, never a scroll bar.
  useLayoutEffect(() => {
    const element = field.current
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${element.scrollHeight}px`
  }, [name])

  useEffect(() => {
    if (!selectOnOpen) return
    field.current?.focus()
    field.current?.select()
  }, [selectOnOpen])

  useEffect(() => {
    if (refocus.current === null || creating) return
    const target = refocus.current === 'field' ? field.current : createButton.current
    target?.focus()
    refocus.current = null
  })

  const submit = async () => {
    if (submitting.current || !submittable) return
    submitting.current = true
    setCreating(true)
    setFeedback(null)
    try {
      await onSubmit(name.trim())
      setName('')
      if (onDone) return onDone()
      refocus.current = 'field'
      setFeedback({ kind: 'success', message: CREATED })
    } catch (failure) {
      // The name stays, so it can be corrected, or the creation tried again.
      refocus.current = 'create'
      setFeedback({ kind: 'error', message: errorMessage(failure) })
    } finally {
      submitting.current = false
      setCreating(false)
    }
  }

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Escape' && onCancel && !creating) {
      event.preventDefault()
      event.stopPropagation()
      return onCancel()
    }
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
            <ActionFieldStatus>{busyLabel}</ActionFieldStatus>
          ) : (
            // Creating: the actions appear once there is a name to clear or create. With a way to give up (renaming),
            // they are always there, and ✕ gives up rather than clearing: emptying the field must not strand it.
            (onCancel || state === 'valid' || state === 'too-long') && (
              <>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={onCancel ? 'Cancel' : 'Clear the name'}
                  onClick={() => {
                    if (onCancel) return onCancel()
                    setName('')
                    setFeedback(null)
                    refocus.current = 'field'
                  }}
                >
                  <X aria-hidden />
                </Button>
                <Button ref={createButton} type="button" disabled={!submittable} onClick={submit}>
                  <SubmitIcon aria-hidden />
                  {submitLabel}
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
          className="min-h-9 min-w-0 flex-1 resize-none overflow-hidden rounded-md bg-transparent py-1.5 pl-3 type-entity-name wrap-anywhere outline-none placeholder:text-muted-foreground"
        />
      </ActionField>
      {(feedback || showCounter) && (
        <div className="mt-2 flex items-start gap-4">
          {feedback && <FieldFeedback feedback={feedback} className="mt-0 flex-1" />}
          {showCounter && (
            <p id={`${ids}-counter`} aria-live="polite" className="ml-auto type-meta whitespace-nowrap text-muted-foreground type-numeric">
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
