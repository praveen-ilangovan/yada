import { describe, expect, it } from 'vitest'
import {
  askSelection,
  keptModels,
  providerName,
  resumeSubstitution,
  shownModels,
  type ModelPreferences,
} from '../domain/models.ts'
import type { ConfiguredModel, Conversation, Investigation, Turn } from '../domain/sessions.ts'

const REMEMBERED: ModelPreferences = { investigator: 'qwen3.8-27b', curator: 'gemma4-31b' }

function configured(profile: string | null, display_name: string): ConfiguredModel {
  return {
    profile,
    display_name,
    provider: 'ollama',
    name: display_name,
    revision: null,
    context_window: 262_144,
    max_output_tokens: 16_384,
  }
}

function investigation(overrides: Partial<Investigation> = {}): Investigation {
  return {
    id: 'job-1',
    operation: 'ask',
    status: 'succeeded',
    turn: 1,
    question: 'Why?',
    started: true,
    unstarted_question: null,
    error: null,
    submitted_at: 'then',
    finished_at: 'now',
    stop_requested_at: null,
    ...overrides,
  }
}

function turn(state: Turn['state']): Turn {
  return {
    number: 1,
    question: 'Why?',
    state,
    outcome: state === 'finished' ? 'answered' : 'step_limit',
    reason: null,
    answer: null,
    citations: [],
    sources: [],
    validation: null,
    warnings: [],
    activity: [],
  }
}

function conversation(
  turns: Turn[],
  latest: Investigation | null = investigation(),
  resume_models: Conversation['resume_models'] = null,
): Conversation {
  const session = {
    id: 's1',
    title: 'Session 1',
    collection_id: 'c1',
    collection_name: 'Research',
    created_at: 'then',
    last_active_at: 'now',
    investigation: latest,
  }
  return { session, turns, cursor: 3, resume_models }
}

const RECORDED = { investigator: configured('gpt-oss-20b', 'GPT-OSS 20B'), curator: configured(null, 'gemma4:31b') }

describe('the models a resume keeps', () => {
  it("are an unfinished turn's last recorded ones, a curator the settings configured kept by its label", () => {
    expect(keptModels(conversation([turn('paused')], investigation(), RECORDED))).toEqual({
      investigator: { profile: 'gpt-oss-20b', label: 'GPT-OSS 20B' },
      curator: { profile: null, label: 'gemma4:31b' },
    })
  })

  it('are the ones a question that never started was asked with', () => {
    const asked = investigation({ status: 'failed', started: false, unstarted_question: 'Why?', investigator: 'a', curator: 'c' })

    expect(keptModels(conversation([], asked))).toEqual({
      investigator: { profile: 'a', label: 'a' },
      curator: { profile: 'c', label: 'c' },
    })
  })

  it('are none for a legacy turn, a question asked without a selection, or nothing to resume', () => {
    const unselected = investigation({ status: 'failed', started: false, unstarted_question: 'Why?' })

    expect(keptModels(conversation([turn('paused')]))).toBeNull()
    expect(keptModels(conversation([], unselected))).toBeNull()
    expect(keptModels(conversation([turn('finished')], investigation(), RECORDED))).toBeNull()
  })
})

describe('the models shown, asked with and resumed with', () => {
  const kept = keptModels(conversation([turn('paused')], investigation(), RECORDED))

  it('show what was just chosen, else what a resume keeps, else what is remembered', () => {
    expect(shownModels(null, REMEMBERED, {})).toEqual(REMEMBERED)
    expect(shownModels(kept, REMEMBERED, {})).toEqual({ investigator: 'gpt-oss-20b', curator: null })
    expect(shownModels(kept, REMEMBERED, { curator: 'gemma4-31b' })).toEqual({
      investigator: 'gpt-oss-20b',
      curator: 'gemma4-31b',
    })
  })

  it('ask with what is shown, a kept model that is not a profile replaced by the one remembered', () => {
    expect(askSelection({ investigator: 'gpt-oss-20b', curator: null }, REMEMBERED)).toEqual({
      investigator: 'gpt-oss-20b',
      curator: 'gemma4-31b',
    })
    expect(askSelection({ investigator: null, curator: null }, undefined)).toBeNull()
  })

  it('resume with only what was substituted, or, keeping nothing, with both shown', () => {
    expect(resumeSubstitution(kept, shownModels(kept, REMEMBERED, {}), {})).toEqual({})
    expect(resumeSubstitution(kept, shownModels(kept, REMEMBERED, { investigator: 'x' }), { investigator: 'x' }))
      .toEqual({ investigator: 'x' })
    expect(resumeSubstitution(null, shownModels(null, REMEMBERED, {}), {})).toEqual(REMEMBERED)
    expect(resumeSubstitution(null, { investigator: 'x', curator: null }, {})).toBeNull()
  })
})

describe('a model\'s provider, as people see it', () => {
  it('is named from the provider its profile configures, and shown as configured when YADA does not know it', () => {
    expect(providerName('ollama')).toBe('Ollama')
    expect(providerName('openai_responses')).toBe('OpenAI')
    expect(providerName('openai_compatible')).toBe('OpenAI-compatible')
    expect(providerName('vertex')).toBe('vertex')
  })
})
