import { useState } from 'react'
import { AnswerPanel } from '../components/AnswerPanel'
import { AskPanel } from '../components/AskPanel'
import { CapturePanel } from '../components/CapturePanel'
import { ErrorBanner } from '../components/ErrorBanner'
import { MessagePanel } from '../components/MessagePanel'
import { OcrPanel } from '../components/OcrPanel'
import { StatusBar } from '../components/StatusBar'
import { useBackendStatus } from '../hooks/useBackendStatus'
import { errorText, type StringKey } from '../i18n/strings'
import { ApiError, ask, command, uploadFrame } from '../services/api'
import type { FrameSpec } from '../services/frame'
import type { AskResponse, CommandResponse, FrameResponse, Lang, OcrLangParam, Task } from '../types/api'

interface Props {
  t: (k: StringKey) => string
  lang: Lang
}

interface UiError {
  message: string
  retry?: () => void
}

interface Message {
  key: string // new key = play again
  text: string
  lang: string
  audioUrl: string | null
}

export function Home({ t, lang }: Props) {
  const backend = useBackendStatus()
  const [textLang, setTextLang] = useState<OcrLangParam>('auto')
  const [frame, setFrame] = useState<{ res: FrameResponse; preview: ImageData } | null>(null)
  const [answer, setAnswer] = useState<AskResponse | null>(null)
  const [understood, setUnderstood] = useState<CommandResponse | null>(null)
  const [message, setMessage] = useState<Message | null>(null)
  const [replay, setReplay] = useState(0)
  const [stopSig, setStopSig] = useState(0)
  const [busy, setBusy] = useState<'capture' | 'ask' | null>(null)
  const [error, setError] = useState<UiError | null>(null)

  const fail = (e: unknown, retry?: () => void) => {
    const msg = e instanceof ApiError ? errorText(lang, e.code, e.message) : errorText(lang, 'generic', String(e))
    setError({ message: msg, retry })
  }

  const sendFrame = async (pixels: Uint8Array, spec: FrameSpec, preview: ImageData) => {
    setBusy('capture')
    setError(null)
    setAnswer(null) // a new capture replaces the conversation
    setUnderstood(null)
    setMessage(null)
    try {
      const res = await uploadFrame(pixels, spec.width, spec.height, spec.format, textLang)
      setFrame({ res, preview })
    } catch (e) {
      setFrame(null)
      fail(e, () => sendFrame(pixels, spec, preview))
    } finally {
      setBusy(null)
    }
  }

  const doAsk = async (task: Task) => {
    if (!frame) return
    setBusy('ask')
    setError(null)
    setMessage(null)
    try {
      setAnswer(await ask(task, lang, frame.res.frame_id))
    } catch (e) {
      fail(e, () => doAsk(task))
    } finally {
      setBusy(null)
    }
  }

  /** Free speech/text: the backend's NLP decides; we carry out the action. */
  const doCommand = async (text: string) => {
    setBusy('ask')
    setError(null)
    setMessage(null)
    try {
      const r = await command(text)
      setUnderstood(r)
      const say = (m: string, audioUrl: string | null) =>
        setMessage({ key: crypto.randomUUID(), text: m, lang: r.answer_lang, audioUrl })
      switch (r.action) {
        case 'answer':
          if (r.answer) setAnswer(r.answer)
          break
        case 'repeat':
          setReplay((n) => n + 1)
          break
        case 'stop':
          setStopSig((n) => n + 1)
          break
        case 'capture':
          say(t('doCapture'), null) // the glasses would take a picture here
          break
        default: // need_capture / clarify: VEO's own spoken message
          say(r.message ?? '', r.audio_url)
      }
    } catch (e) {
      fail(e, () => doCommand(text))
    } finally {
      setBusy(null)
    }
  }

  return (
    <main className="container">
      <StatusBar t={t} backend={backend} />
      {error && (
        <ErrorBanner t={t} message={error.message} onRetry={error.retry} onDismiss={() => setError(null)} />
      )}
      <CapturePanel
        t={t}
        busy={busy !== null}
        textLang={textLang}
        onTextLang={setTextLang}
        onFrame={sendFrame}
        onError={(code) => setError({ message: errorText(lang, code) })}
      />
      {busy === 'capture' && <p className="loading">{t('sending')}</p>}
      {frame && <OcrPanel t={t} frame={frame.res} preview={frame.preview} />}
      <AskPanel
        key={frame?.res.frame_id ?? 'none'} // a new capture starts a fresh conversation
        t={t}
        lang={lang}
        hasCapture={!!frame}
        busy={busy !== null}
        understood={understood}
        onAsk={doAsk}
        onCommand={doCommand}
      />
      {busy === 'ask' && <p className="loading">{t('thinking')}</p>}
      {message && <MessagePanel key={message.key} text={message.text} lang={message.lang} audioUrl={message.audioUrl} />}
      {answer && (
        <AnswerPanel
          key={answer.answer_id}
          t={t}
          lang={lang}
          answer={answer}
          replaySignal={replay}
          stopSignal={stopSig}
        />
      )}
    </main>
  )
}
