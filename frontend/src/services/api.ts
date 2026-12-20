// Backend client. All AI/OCR/TTS happens on the backend; no keys in the browser.
// In dev, Vite proxies /api to the backend (vite.config.ts).

import type {
  AskResponse,
  CommandResponse,
  FrameResponse,
  HealthResponse,
  Lang,
  OcrLangParam,
  PixelFormat,
  Task,
} from '../types/api'

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

/** Turn a failed response into ApiError using the backend's {"error": {code, message}} shape. */
export async function toApiError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json()
    if (body?.error?.code) return new ApiError(res.status, body.error.code, body.error.message ?? '')
  } catch {
    // not JSON (e.g. proxy error page)
  }
  return new ApiError(res.status, res.status === 502 || res.status === 504 ? 'backend_unreachable' : 'http_error', `HTTP ${res.status}`)
}

async function request<T>(input: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(input, init)
  } catch {
    throw new ApiError(0, 'backend_unreachable', 'network error')
  }
  if (!res.ok) throw await toApiError(res)
  return (await res.json()) as T
}

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return request('/api/v1/health', { signal })
}

export function uploadFrame(
  pixels: Uint8Array,
  width: number,
  height: number,
  format: PixelFormat,
  lang: OcrLangParam,
): Promise<FrameResponse> {
  const q = new URLSearchParams({ width: String(width), height: String(height), format, lang })
  return request(`/api/v1/frames?${q}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: pixels as BodyInit,
  })
}

export function ask(
  task: Task,
  answerLang: Lang,
  frameId: string,
  question?: string,
): Promise<AskResponse> {
  return request('/api/v1/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ task, answer_lang: answerLang, frame_id: frameId, question }),
  })
}

/** Free speech/text: the backend's NLP (language ID + intent) decides the action. */
export function command(text: string, answerLang?: Lang): Promise<CommandResponse> {
  return request('/api/v1/command', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, answer_lang: answerLang }),
  })
}

/** Fetch answer audio (WAV) as a Blob so errors are visible before playback. */
export async function getAudio(audioUrl: string): Promise<Blob> {
  let res: Response
  try {
    res = await fetch(audioUrl)
  } catch {
    throw new ApiError(0, 'backend_unreachable', 'network error')
  }
  if (!res.ok) throw await toApiError(res)
  return res.blob()
}
