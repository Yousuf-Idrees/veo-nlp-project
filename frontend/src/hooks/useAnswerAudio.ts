import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getAudio } from '../services/api'

export type AudioState = 'idle' | 'loading' | 'playing' | 'stopped' | 'error'

/** Plays the backend's WAV for one answer. Play / stop / repeat (from start).
 *  Use one instance per answer (the parent remounts it with key={answer_id}). */
export function useAnswerAudio(audioUrl: string) {
  const [state, setState] = useState<AudioState>('idle')
  const [error, setError] = useState<ApiError | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const urlRef = useRef<string | null>(null) // object URL of the fetched WAV
  const loadingRef = useRef(false) // ignore overlapping play() calls (e.g. React StrictMode)

  // Stop and free the audio when this answer goes away.
  useEffect(
    () => () => {
      audioRef.current?.pause()
      if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    },
    [],
  )

  const play = useCallback(async () => {
    if (loadingRef.current) return
    setError(null)
    loadingRef.current = true
    try {
      if (!audioRef.current) {
        setState('loading')
        const blob = await getAudio(audioUrl)
        urlRef.current = URL.createObjectURL(blob)
        const el = new Audio(urlRef.current)
        el.onended = () => setState('stopped')
        audioRef.current = el
      }
      audioRef.current.currentTime = 0
      await audioRef.current.play() // rejects if the browser blocks playback
      setState('playing')
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, 'audio_play', String(e)))
      setState('error')
    } finally {
      loadingRef.current = false
    }
  }, [audioUrl])

  const stop = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.currentTime = 0
    }
    setState('stopped')
  }, [])

  return { state, error, play, stop }
}
