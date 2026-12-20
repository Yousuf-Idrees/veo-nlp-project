// Mirrors backend/app/schemas (see docs/api.md).

export type Lang = 'en' | 'ar'
export type PixelFormat = 'gray8' | 'rgb565_be' | 'rgb565_le'
export type OcrStatus = 'ok' | 'no_text' | 'low_quality'
export type Task = 'read' | 'explain' | 'summarize' | 'translate' | 'ask'

export interface OcrLine {
  text: string
  confidence: number
  box: [number, number, number, number]
}

export type OcrLangParam = Lang | 'auto'

export interface Entity {
  type: 'PRICE' | 'TOTAL' | 'PERCENT' | 'DATE' | 'EXPIRY' | 'TIME' | 'PHONE' | 'QUANTITY'
  text: string
  value: string
  line: number
}

export interface FrameResponse {
  frame_id: string
  width: number
  height: number
  pixel_format: PixelFormat
  received_bytes: number
  decoded_channels: number
  ocr: {
    lang: Lang
    detected_lang: 'en' | 'ar' | 'unknown' | null
    status: OcrStatus
    text: string
    mean_confidence: number
    lines: OcrLine[]
  }
  nlp: {
    doc_type: { label: string; confidence: number }
    entities: Entity[]
  }
}

export interface Faithfulness {
  supported: boolean
  score: number
  unsupported_sentences: string[]
  cross_lingual: boolean
  model: string
}

export interface AskResponse {
  frame_id: string
  task: Task
  ocr_status: OcrStatus
  ocr_text: string
  answer: string
  answer_lang: Lang
  source: 'ocr' | 'table' | 'extractive' | 'mt' | 'ai' | 'system'
  answered: boolean
  needs_recapture: boolean
  sensitive: boolean
  unverified_numbers: string[]
  model: string | null
  doc_type: string
  faithfulness: Faithfulness | null
  answer_id: string
  audio_url: string
}

export type CommandAction =
  | 'capture'
  | 'answer'
  | 'repeat'
  | 'stop'
  | 'need_capture'
  | 'clarify'
  | 'out_of_scope'

export interface CommandResponse {
  text_lang: 'en' | 'ar' | 'unknown'
  arabizi: boolean
  intent: string
  confidence: number
  top: { intent: string; p: number }[]
  answer_lang: Lang
  action: CommandAction
  message: string | null
  audio_url: string | null
  answer: AskResponse | null
}

export interface HealthResponse {
  status: string
  version: string
}
