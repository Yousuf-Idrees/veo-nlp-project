import { useEffect, useRef } from 'react'
import { useAnswerAudio } from '../hooks/useAnswerAudio'
import { errorText, type StringKey } from '../i18n/strings'
import type { AskResponse, Lang } from '../types/api'

interface Props {
  t: (k: StringKey) => string
  lang: Lang
  answer: AskResponse
  replaySignal: number // incremented by a "repeat" command
  stopSignal: number // incremented by a "stop" command
}

export function AnswerPanel({ t, lang, answer, replaySignal, stopSignal }: Props) {
  const audio = useAnswerAudio(answer.audio_url)
  const { play, stop } = audio
  const first = useRef({ replay: replaySignal, stop: stopSignal })

  // Speak each new answer once (browsers may block this; then the user presses Play).
  useEffect(() => {
    play()
  }, [play])
  // Voice commands "repeat" / "stop" (skip the values present at mount).
  useEffect(() => {
    if (replaySignal !== first.current.replay) play()
  }, [replaySignal, play])
  useEffect(() => {
    if (stopSignal !== first.current.stop) stop()
  }, [stopSignal, stop])

  const sourceLabel =
    answer.source === 'ai' ? `${t('source_ai')} · ${answer.model}` : t(`source_${answer.source}` as StringKey)
  const f = answer.faithfulness

  return (
    <section className="card" aria-live="polite">
      <h2>{t('answerTitle')}</h2>
      <p className="badge" data-testid="answer-source">
        {sourceLabel}
      </p>
      <p className="answer" dir={answer.answer_lang === 'ar' ? 'rtl' : 'ltr'} data-testid="answer-text">
        {answer.answer}
      </p>

      {f && (
        <div className={f.supported ? 'ok-text' : 'warn'} data-testid="faithfulness">
          {f.supported ? (
            <p>✓ {t('faithOk')}</p>
          ) : (
            <>
              <p>⚠ {t('faithBad')}</p>
              <ul>
                {f.unsupported_sentences.map((s, i) => (
                  <li key={i}>
                    <bdi>{s}</bdi>
                  </li>
                ))}
              </ul>
            </>
          )}
          {f.cross_lingual && <p className="note">{t('faithCross')}</p>}
        </div>
      )}
      {answer.sensitive && <p className="warn">{t('sensitive')}</p>}
      {answer.needs_recapture ? (
        <p className="warn">{t('recapture')}</p>
      ) : (
        !answer.answered && <p className="warn">{t('notAnswered')}</p>
      )}
      {answer.unverified_numbers.length > 0 && (
        <p className="warn">
          {t('unverified')} {answer.unverified_numbers.join(', ')}
        </p>
      )}

      <div className="row">
        {audio.state === 'playing' ? (
          <button onClick={audio.stop}>{t('stop')}</button>
        ) : (
          <button onClick={audio.play} disabled={audio.state === 'loading'}>
            {audio.state === 'idle' || audio.state === 'error' ? t('play') : t('repeat')}
          </button>
        )}
        <span className="hint" data-testid="audio-state" data-state={audio.state}>
          {audio.state === 'loading' ? t('audioLoading') : audio.state === 'playing' ? t('audioPlaying') : ''}
        </span>
      </div>
      {audio.error && <p className="error-text">{errorText(lang, audio.error.code, audio.error.message)}</p>}
    </section>
  )
}
