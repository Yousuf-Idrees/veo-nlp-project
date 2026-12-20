import { useEffect, useRef, useState } from 'react'
import type { StringKey } from '../i18n/strings'
import { FRAME_SPECS, toFrame, type FrameSpec } from '../services/frame'
import type { OcrLangParam } from '../types/api'

interface Props {
  t: (k: StringKey) => string
  busy: boolean
  textLang: OcrLangParam
  onTextLang: (l: OcrLangParam) => void
  onFrame: (pixels: Uint8Array, spec: FrameSpec, preview: ImageData) => void
  onError: (code: string) => void
}

export function CapturePanel({ t, busy, textLang, onTextLang, onFrame, onError }: Props) {
  const [specKey, setSpecKey] = useState<keyof typeof FRAME_SPECS>('qvga_gray')
  const [stream, setStream] = useState<MediaStream | null>(null)
  const videoRef = useRef<HTMLVideoElement>(null)
  const spec = FRAME_SPECS[specKey]

  useEffect(() => {
    if (videoRef.current) videoRef.current.srcObject = stream
    return () => stream?.getTracks().forEach((tr) => tr.stop())
  }, [stream])

  const fromFile = async (file: File) => {
    try {
      const bmp = await createImageBitmap(file)
      const { pixels, preview } = toFrame(bmp, bmp.width, bmp.height, spec)
      bmp.close()
      onFrame(pixels, spec, preview)
    } catch {
      onError('image')
    }
  }

  const openCamera = async () => {
    try {
      setStream(await navigator.mediaDevices.getUserMedia({ video: true, audio: false }))
    } catch {
      onError('camera')
    }
  }

  const snap = () => {
    const v = videoRef.current
    if (!v || !v.videoWidth) return
    const { pixels, preview } = toFrame(v, v.videoWidth, v.videoHeight, spec)
    onFrame(pixels, spec, preview)
  }

  return (
    <section className="card">
      <h2>{t('captureTitle')}</h2>
      <p className="note">{t('simulatedNote')}</p>

      <div className="row">
        <label>
          {t('textLanguage')}{' '}
          <select value={textLang} onChange={(e) => onTextLang(e.target.value as OcrLangParam)}>
            <option value="auto">{t('textAuto')}</option>
            <option value="en">English</option>
            <option value="ar">العربية</option>
          </select>
        </label>
        <label>
          {t('frameFormat')}{' '}
          <select value={specKey} onChange={(e) => setSpecKey(e.target.value)}>
            {Object.keys(FRAME_SPECS).map((k) => (
              <option key={k} value={k}>
                {t(`fmt_${k}` as StringKey)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="row">
        <label className={`button ${busy ? 'disabled' : ''}`}>
          {t('chooseImage')}
          <input
            type="file"
            accept="image/*"
            hidden
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0]
              e.target.value = '' // allow choosing the same file again
              if (f) fromFile(f)
            }}
          />
        </label>
        {stream ? (
          <>
            <button onClick={snap} disabled={busy}>
              {t('snap')}
            </button>
            <button className="secondary" onClick={() => setStream(null)}>
              {t('stopCamera')}
            </button>
          </>
        ) : (
          <button className="secondary" onClick={openCamera} disabled={busy}>
            {t('startCamera')}
          </button>
        )}
        <button disabled title={t('captureFromGlassesOff')}>
          {t('captureFromGlasses')}
        </button>
      </div>
      <p className="hint">{t('captureFromGlassesOff')}</p>
      {stream && <video ref={videoRef} autoPlay playsInline muted className="video" />}
    </section>
  )
}
