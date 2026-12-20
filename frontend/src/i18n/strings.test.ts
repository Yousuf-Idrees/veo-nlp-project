import { describe, expect, it } from 'vitest'
import { STRINGS, errorText } from './strings'

describe('i18n', () => {
  it('English and Arabic have exactly the same keys, none empty', () => {
    expect(Object.keys(STRINGS.ar).sort()).toEqual(Object.keys(STRINGS.en).sort())
    for (const lang of ['en', 'ar'] as const) {
      for (const [k, v] of Object.entries(STRINGS[lang])) expect(v.trim(), `${lang}.${k}`).not.toBe('')
    }
  })

  it('Arabic strings are actually Arabic (except brand/technical ones)', () => {
    const latinOnly = Object.entries(STRINGS.ar).filter(([, v]) => !/[؀-ۿ]/.test(v))
    expect(latinOnly.map(([k]) => k).sort()).toEqual(['language', 'title'])
  })

  it('covers every backend error code the app can receive', () => {
    const codes = [
      'backend_unreachable', 'no_capture', 'capture_expired', 'ai_quota_exceeded', 'ai_unavailable',
      'ai_not_configured', 'ai_bad_response', 'tts_not_ready', 'ocr_failed',
    ]
    for (const c of codes) {
      expect(errorText('en', c)).toBe(STRINGS.en[`err_${c}` as keyof typeof STRINGS.en])
      expect(errorText('ar', c)).toBe(STRINGS.ar[`err_${c}` as keyof typeof STRINGS.ar])
    }
  })

  it('unknown codes fall back to a generic message with the detail', () => {
    expect(errorText('en', 'weird', 'HTTP 418')).toBe('Something went wrong: HTTP 418')
  })
})
