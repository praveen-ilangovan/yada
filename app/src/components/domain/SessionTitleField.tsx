// A session's title, edited in place (in Recents): the field starts with the title, selected, so typing replaces it.
// Enter, or leaving the field, renames it when the title changed and follows the rule for names (@yada/core's, as the
// API counts); Escape gives up. A title outside the rule, or a rename the API refuses, keeps the field, with the
// reason. What renaming does is `onSubmit`'s.
import { errorMessage, SESSION_TITLE_MAX, SESSION_TITLE_MIN, sessionTitleState } from '@yada/core'
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'

import { SidebarInput } from '@/components/ui/sidebar'

interface Props {
  title: string
  /** Renames the session; resolves once done, rejects with the reason it was not. */
  onSubmit: (title: string) => Promise<unknown>
  /** Called once renamed, or when there was nothing to rename. */
  onDone: () => void
  /** Called to give up (Escape). */
  onCancel: () => void
}

const RULE = `A title has ${SESSION_TITLE_MIN} to ${SESSION_TITLE_MAX} characters.`

export function SessionTitleField({ title, onSubmit, onDone, onCancel }: Props) {
  const [text, setText] = useState(title)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const submitting = useRef(false) // set at once: Enter then the blur it may cause submit once
  const field = useRef<HTMLInputElement>(null)
  const ids = useId()

  useEffect(() => {
    field.current?.focus()
    field.current?.select()
  }, [])

  const submit = async () => {
    if (submitting.current) return
    if (text.trim() === title.trim()) return onDone() // nothing to rename
    if (sessionTitleState(text) !== 'valid') return setError(RULE)
    submitting.current = true
    setSaving(true)
    setError(null)
    try {
      await onSubmit(text.trim())
      onDone()
    } catch (failure) {
      setError(errorMessage(failure))
      field.current?.focus()
    } finally {
      submitting.current = false
      setSaving(false)
    }
  }

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Escape') {
      event.preventDefault()
      event.stopPropagation()
      return onCancel()
    }
    if (event.key !== 'Enter' || event.nativeEvent.isComposing) return
    event.preventDefault()
    void submit()
  }

  return (
    <div className="px-1 py-0.5">
      <label htmlFor={`${ids}-title`} className="sr-only">
        Session title
      </label>
      <SidebarInput
        ref={field}
        id={`${ids}-title`}
        value={text}
        readOnly={saving}
        aria-invalid={error !== null}
        aria-describedby={error ? `${ids}-error` : undefined}
        onChange={(event) => {
          setText(event.target.value)
          setError(null)
        }}
        onKeyDown={onKeyDown}
        onBlur={() => {
          if (error === null) void submit()
        }}
        typography="type-entity-field"
        className="h-8"
      />
      {error && (
        <p id={`${ids}-error`} role="alert" className="mt-1 px-1 type-meta">
          {error}
        </p>
      )}
    </div>
  )
}
