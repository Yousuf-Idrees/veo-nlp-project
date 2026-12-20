import { useCallback, useRef, useState } from 'react'
import type { Lang } from '../types/api'

// Minimal typing for the (non-standard, prefixed in Chrome) Web Speech API.
interface Recognition {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
  start(): void
  stop(): void
}
type RecognitionCtor = new () => Recognition

function getCtor(): RecognitionCtor | null {
  const w = window as unknown as Record<string, RecognitionCtor | undefined>
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

/** One-shot voice input (press, speak, get text). Not continuous / not hands-free. */
export function useSpeechInput(onText: (text: string) => void) {
  const supported = getCtor() !== null
  const [listening, setListening] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const recRef = useRef<Recognition | null>(null)

  const start = useCallback(
    (lang: Lang) => {
      const Ctor = getCtor()
      if (!Ctor) return
      setError(null)
      const rec = new Ctor()
      rec.lang = lang === 'ar' ? 'ar-EG' : 'en-US' // fixtures are Egyptian-style text
      rec.interimResults = false
      rec.maxAlternatives = 1
      rec.onresult = (e) => {
        const text = e.results[0]?.[0]?.transcript?.trim()
        if (text) onText(text)
      }
      rec.onerror = (e) => setError(e.error)
      rec.onend = () => setListening(false)
      recRef.current = rec
      rec.start()
      setListening(true)
    },
    [onText],
  )

  const stop = useCallback(() => recRef.current?.stop(), [])

  return { supported, listening, error, start, stop }
}
