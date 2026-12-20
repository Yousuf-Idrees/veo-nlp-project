import { useCallback, useState } from 'react'
import { useSpeechInput } from '../hooks/useSpeechInput'
import type { StringKey } from '../i18n/strings'
import type { CommandResponse, Lang, Task } from '../types/api'

interface Props {
  t: (k: StringKey) => string
  lang: Lang
  hasCapture: boolean
  busy: boolean
  understood: CommandResponse | null
  onAsk: (task: Task) => void
  onCommand: (text: string) => void
}

const QUICK: Task[] = ['read', 'explain', 'summarize', 'translate']

export function AskPanel({ t, lang, hasCapture, busy, understood, onAsk, onCommand }: Props) {
  const [text, setText] = useState('')
  const onSpoken = useCallback((spoken: string) => setText(spoken), [])
  const mic = useSpeechInput(onSpoken)

  const submit = () => {
    const q = text.trim()
    if (q) onCommand(q)
  }

  return (
    <section className="card">
      <h2>{t('askTitle')}</h2>
      {!hasCapture && <p className="hint">{t('needCapture')}</p>}
      <div className="row">
        {QUICK.map((task) => (
          <button key={task} onClick={() => onAsk(task)} disabled={!hasCapture || busy}>
            {t(`task_${task}` as StringKey)}
          </button>
        ))}
      </div>
      {/* Free speech/text always works: VEO's NLP decides what to do (even "read this"). */}
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <input
          className="question"
          dir="auto"
          value={text}
          maxLength={500}
          onChange={(e) => setText(e.target.value)}
          placeholder={t('questionPlaceholder')}
          aria-label={t('questionPlaceholder')}
        />
        <button type="submit" disabled={busy || !text.trim()}>
          {t('askButton')}
        </button>
        <button
          type="button"
          className="secondary"
          disabled={!mic.supported}
          title={mic.supported ? t('micPrivacy') : t('micUnsupported')}
          onClick={() => (mic.listening ? mic.stop() : mic.start(lang))}
        >
          {mic.listening ? t('micListening') : t('mic')}
        </button>
      </form>
      {understood && (
        <p className="row" data-testid="understood">
          <span className="chip">
            {t('understood')}: {t(`intent_${understood.intent}` as StringKey)} (
            {Math.round(understood.confidence * 100)}%) · {t(`lang_${understood.text_lang}` as StringKey)}
          </span>
          {understood.arabizi && <span className="chip">{t('arabizi')}</span>}
        </p>
      )}
      {!mic.supported && <p className="hint">{t('micUnsupported')}</p>}
      {mic.error && <p className="hint error-text">{mic.error}</p>}
      <p className="note">{t('aiPrivacy')}</p>
      {mic.supported && <p className="note">{t('micPrivacy')}</p>}
    </section>
  )
}
