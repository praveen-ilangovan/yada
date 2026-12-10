import { describe, expect, it } from 'vitest'
import { createYadaClient } from '../api/client.ts'
import { getModelPreferences, listModels, setModelPreferences } from '../api/models.ts'
import { curators, type Model } from '../domain/models.ts'

const AVAILABLE = { model: 'gemma4:31b', available: true, reason: null }
const GEMMA: Model = {
  id: 'gemma4-31b',
  display_name: 'Gemma 4 31B',
  provider: 'ollama',
  provider_name: null,
  investigator: AVAILABLE,
  curator: AVAILABLE,
}
const LUNA: Model = {
  id: 'gpt-6-luna',
  display_name: 'GPT-6 Luna',
  provider: 'openai_responses',
  provider_name: null,
  investigator: { model: 'gpt-6-luna', available: false, reason: 'no API key is configured (YADA_LLM_API_KEY)' },
  curator: null,
}

/** A client whose requests are recorded (with their bodies) and answered with `status` and `body`. */
function recording(status: number, body: unknown) {
  const seen: [string, string, unknown][] = []
  const client = createYadaClient({
    baseUrl: 'http://yada.test',
    fetch: async (input) => {
      const request = input as Request
      const text = await request.text()
      seen.push([request.method, new URL(request.url).pathname, text ? JSON.parse(text) : undefined])
      return Response.json(body, { status, headers: { 'Content-Type': 'application/json' } })
    },
  })
  return { client, seen }
}

describe('models', () => {
  it('are listed with their availability, and those that curate are the curators', async () => {
    const { client, seen } = recording(200, [GEMMA, LUNA])

    const models = await listModels(client)

    expect(models).toEqual([GEMMA, LUNA])
    expect(curators(models)).toEqual([GEMMA])
    expect(seen).toEqual([['GET', '/api/v1/models', undefined]])
  })

  it('remembered as chosen: read, then one of them chosen, the other kept by the API', async () => {
    const read = recording(200, { investigator: 'gemma4-31b', curator: 'gemma4-31b' })
    expect(await getModelPreferences(read.client)).toEqual({ investigator: 'gemma4-31b', curator: 'gemma4-31b' })
    const chosen = recording(200, { investigator: 'gpt-6-luna', curator: 'gemma4-31b' })
    expect(await setModelPreferences(chosen.client, { investigator: 'gpt-6-luna' })).toEqual({
      investigator: 'gpt-6-luna',
      curator: 'gemma4-31b',
    })

    expect([...read.seen, ...chosen.seen]).toEqual([
      ['GET', '/api/v1/preferences/models', undefined],
      ['PUT', '/api/v1/preferences/models', { investigator: 'gpt-6-luna' }],
    ])
  })

  it('a choice the API refuses fails with its reason', async () => {
    const { client } = recording(422, { detail: "model profile 'gpt-6-luna' cannot curate" })

    await expect(setModelPreferences(client, { curator: 'gpt-6-luna' })).rejects.toMatchObject({
      status: 422,
      message: "model profile 'gpt-6-luna' cannot curate",
    })
  })
})
