import { useEffect } from 'react'
import { useAnswerAudio } from '../hooks/useAnswerAudio'

interface Props {
  text: string
  lang: string
  audioUrl: string | null
}

/** A spoken system message from VEO (e.g. "take a picture first"). Plays once. */
export function MessagePanel({ text, lang, audioUrl }: Props) {
  const audio = useAnswerAudio(audioUrl ?? '')
  const { play } = audio
  useEffect(() => {
    if (audioUrl) play()
  }, [audioUrl, play])
  return (
    <p className="card message" dir={lang === 'ar' ? 'rtl' : 'ltr'} role="status" data-testid="message">
      {text}
    </p>
  )
}
