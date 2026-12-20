import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, ask, command, toApiError, uploadFrame } from './api'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

afterEach(() => vi.unstubAllGlobals())

describe('toApiError', () => {
  it('reads the backend error shape', async () => {
    const e = await toApiError(json(429, { error: { code: 'ai_quota_exceeded', message: 'limit' } }))
    expect([e.status, e.code, e.message]).toEqual([429, 'ai_quota_exceeded', 'limit'])
  })
  it('treats a non-JSON 502 (dev proxy, backend down) as unreachable', async () => {
    expect((await toApiError(new Response('Bad gateway', { status: 502 }))).code).toBe('backend_unreachable')
  })
})

describe('requests (fetch stubbed: checks what the app sends)', () => {
  it('uploads raw bytes with size/format/lang in the query', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(200, { frame_id: 'f' }))
    vi.stubGlobal('fetch', fetchMock)
    await uploadFrame(new Uint8Array(76800), 320, 240, 'gray8', 'ar')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/frames?width=320&height=240&format=gray8&lang=ar')
    expect(init.headers['Content-Type']).toBe('application/octet-stream')
    expect((init.body as Uint8Array).length).toBe(76800)
  })

  it('sends the task, answer language and frame id', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(200, {}))
    vi.stubGlobal('fetch', fetchMock)
    await ask('ask', 'ar', 'f1', 'كم السعر؟')
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      task: 'ask', answer_lang: 'ar', frame_id: 'f1', question: 'كم السعر؟',
    })
  })

  it('sends free text to /command (language left to the backend NLP)', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(200, {}))
    vi.stubGlobal('fetch', fetchMock)
    await command('el se3r kam')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/command')
    expect(JSON.parse(init.body)).toEqual({ text: 'el se3r kam' })
  })

  it('network failure becomes backend_unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('fetch failed')))
    await expect(ask('read', 'en', 'f1')).rejects.toMatchObject({ code: 'backend_unreachable' })
    await expect(ask('read', 'en', 'f1')).rejects.toBeInstanceOf(ApiError)
  })
})
