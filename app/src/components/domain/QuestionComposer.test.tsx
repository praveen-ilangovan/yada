import { ApiError, type Investigation, type KeptModels, type Model, type Session, type ShownModels, type Turn } from '@yada/core'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { QuestionComposer } from './QuestionComposer'

function investigation(status: Investigation['status'], more: Partial<Investigation> = {}): Investigation {
  return {
    id: 'job-1',
    operation: 'ask',
    status,
    turn: 1,
    question: 'Why?',
    started: true,
    unstarted_question: null,
    error: null,
    submitted_at: 'then',
    started_at: null,
    phase: null,
    finished_at: null,
    stop_requested_at: null,
    ...more,
  }
}

function session(latest: Investigation | null = null): Session {
  return {
    id: 's1',
    title: 'Session 1',
    collection_id: 'c1',
    collection_name: 'Research',
    created_at: 'then',
    last_active_at: 'now',
    investigation: latest,
  }
}

const finished: Turn = {
  number: 1,
  question: 'Why?',
  state: 'finished',
  outcome: 'answered',
  reason: null,
  answer: 'Because.',
  citations: [],
  sources: [],
  validation: 'valid',
  warnings: [],
  activity: [],
}
const paused: Turn = { ...finished, state: 'paused', outcome: 'step_limit', answer: null, reason: 'It reached its step limit.' }

const GEMMA: Model = {
  id: 'gemma4-31b',
  display_name: 'Gemma 4 31B',
  provider: 'ollama',
  provider_name: null,
  investigator: { model: 'gemma4:31b', available: true, reason: null },
  curator: { model: 'gemma4:31b', available: true, reason: null },
}
const LUNA: Model = {
  id: 'gpt-6-luna',
  display_name: 'GPT-6 Luna',
  provider: 'openai_responses',
  provider_name: null,
  investigator: { model: 'gpt-6-luna', available: false, reason: 'no API key is configured' },
  curator: null,
}
const MODELS = [GEMMA, LUNA]
const REMEMBERED: ShownModels = { investigator: 'gemma4-31b', curator: 'gemma4-31b' }

function show(
  props: {
    session?: Session
    turns?: Turn[]
    pending?: 'ask' | 'stop' | 'resume' | null
    error?: unknown
    shown?: ShownModels
    kept?: KeptModels | null
  } = {},
) {
  const callbacks = { onAsk: vi.fn(), onStop: vi.fn(), onResume: vi.fn(), onChooseModel: vi.fn(), onCheckModels: vi.fn() }
  function Composer() {
    const [draft, setDraft] = useState('')
    return (
      <QuestionComposer
        session={props.session ?? session()}
        turns={props.turns ?? [finished]}
        draft={draft}
        onDraftChange={setDraft}
        pending={props.pending ?? null}
        error={props.error ?? null}
        autoFocus={false}
        models={MODELS}
        shown={props.shown ?? REMEMBERED}
        kept={props.kept ?? null}
        {...callbacks}
      />
    )
  }
  render(<Composer />)
  return callbacks
}

const box = () => screen.getByRole('textbox', { name: 'Question' })

describe('the question composer', () => {
  it('asks the question written, trimmed, with Enter or the Ask button, never a blank one', async () => {
    const { onAsk } = show()
    const user = userEvent.setup()

    expect(box()).toHaveAttribute('placeholder', 'Ask a question…') // the same for every collection
    expect(screen.getByRole('button', { name: 'Ask' })).toBeDisabled()
    await user.type(box(), '   {Enter}')
    expect(onAsk).not.toHaveBeenCalled()

    await user.type(box(), 'What does it protect?  {Enter}')
    expect(onAsk).toHaveBeenLastCalledWith('What does it protect?')
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(onAsk).toHaveBeenCalledTimes(2)
  })

  it('adds a line with Shift+Enter, and never sends while an input method is composing', async () => {
    const { onAsk } = show()
    const user = userEvent.setup()

    await user.type(box(), 'First{Shift>}{Enter}{/Shift}second')
    expect(box()).toHaveValue('First\nsecond')
    fireEvent.keyDown(box(), { key: 'Enter', isComposing: true })
    expect(onAsk).not.toHaveBeenCalled()
  })

  it.each([['queued' as const], ['running' as const]])('offers Stop while the analysis is %s, the draft still editable', async (status) => {
    const { onAsk, onStop } = show({ session: session(investigation(status)), turns: [] })
    const user = userEvent.setup()

    await user.type(box(), 'And then?{Enter}')
    expect(box()).toHaveValue('And then?')
    expect(onAsk).not.toHaveBeenCalled()
    expect(screen.queryByRole('button', { name: 'Ask' })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Stop analysis' }))
    expect(onStop).toHaveBeenCalledOnce()
  })

  it('says it is stopping once asked to', () => {
    show({ session: session(investigation('running', { stop_requested_at: 'now' })), turns: [] })

    expect(screen.getByRole('button', { name: /Stopping/ })).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Stop analysis' })).toBeNull()
  })

  it('says a turn did not finish, and offers only Resume: no new question until it has', async () => {
    const { onAsk, onResume } = show({ session: session(investigation('succeeded')), turns: [finished, { ...paused, number: 2 }] })
    const user = userEvent.setup()

    expect(screen.getByText(/did not finish\. Resume it to continue/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ask' })).toBeNull()
    await user.type(box(), 'Something else?{Enter}')
    expect(onAsk).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Resume analysis' }))
    expect(onResume).toHaveBeenCalledOnce()
  })

  it('offers to resume a question that never started, or to ask another', async () => {
    const latest = investigation('failed', { turn: 2, started: false, unstarted_question: 'And then?' })
    const { onAsk, onResume } = show({ session: session(latest) })
    const user = userEvent.setup()

    expect(screen.getByText(/did not start\. Resume to ask it again, or ask another/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Resume analysis' }))
    expect(onResume).toHaveBeenCalledOnce()
    await user.type(box(), 'Something else?{Enter}')
    expect(onAsk).toHaveBeenCalledWith('Something else?')
  })

  it('disables its actions while one is under way', async () => {
    show({ pending: 'ask' })
    await userEvent.setup().type(box(), 'Why?')

    expect(screen.getByRole('button', { name: 'Ask' })).toBeDisabled()
  })

  it('says why an action failed', () => {
    show({ error: new ApiError(409, 'the session is being analysed') })

    expect(screen.getByRole('alert')).toHaveTextContent('the session is being analysed')
  })
})

describe('the models', () => {
  it('offers every model as the investigator (shown as the Analyser), named by provider, with its availability, and reports a choice', async () => {
    const { onChooseModel, onCheckModels } = show()
    const user = userEvent.setup()
    const investigator = screen.getByRole('combobox', { name: 'Analyser' })
    expect(investigator).toHaveTextContent('Ollama API · Gemma 4 31B')

    await user.click(investigator)
    expect(onCheckModels).toHaveBeenCalled() // checked again as the list is used
    expect(screen.getAllByRole('option').map((option) => option.textContent)).toEqual([
      'Ollama API · Gemma 4 31B',
      'OpenAI Responses API · GPT-6 LunaUnavailable: no API key is configured',
    ])
    await user.click(screen.getByRole('option', { name: /GPT-6 Luna/ }))
    expect(onChooseModel).toHaveBeenCalledWith('investigator', 'gpt-6-luna')
  })

  it('shows the curator beside the analyser, offering only the models that curate', async () => {
    const { onChooseModel } = show({ shown: { investigator: 'gemma4-31b', curator: null } })
    const user = userEvent.setup()
    expect(screen.queryByRole('button', { name: 'Advanced options' })).toBeNull()

    await user.click(screen.getByRole('combobox', { name: 'Curator' }))
    expect(screen.getAllByRole('option').map((option) => option.textContent)).toEqual(['Ollama API · Gemma 4 31B'])
    await user.click(screen.getByRole('option', { name: /Gemma 4 31B/ }))
    expect(onChooseModel).toHaveBeenCalledWith('curator', 'gemma4-31b')
  })

  it('never disables asking for a model shown as unavailable: the attempt says what failed', async () => {
    const { onAsk } = show({ shown: { investigator: 'gpt-6-luna', curator: 'gemma4-31b' } })

    await userEvent.type(box(), 'Why?{Enter}')

    expect(onAsk).toHaveBeenCalledWith('Why?')
  })

  it('shows a kept model that is not one to choose as kept, for a resume', async () => {
    const kept: KeptModels = {
      investigator: { profile: 'gemma4-31b', label: 'Gemma 4 31B' },
      curator: { profile: null, label: 'gemma4:31b' },
    }
    show({ turns: [paused], shown: { investigator: 'gemma4-31b', curator: null }, kept })

    expect(screen.getByRole('combobox', { name: 'Curator' })).toHaveTextContent('gemma4:31b (as last run)')
    expect(screen.getByRole('button', { name: 'Resume analysis' })).toBeEnabled()
  })
})
