import { useEffect, useRef } from 'react'
import type { StringKey } from '../i18n/strings'
import type { FrameResponse } from '../types/api'

interface Props {
  t: (k: StringKey) => string
  frame: FrameResponse
  preview: ImageData
}

export function OcrPanel({ t, frame, preview }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const { ocr } = frame

  useEffect(() => {
    canvasRef.current?.getContext('2d')?.putImageData(preview, 0, 0)
  }, [preview])

  return (
    <section className="card">
      <h2>{t('ocrTitle')}</h2>
      <div className="ocr-layout">
        <figure>
          <canvas
            ref={canvasRef}
            width={preview.width}
            height={preview.height}
            className="frame-preview"
            aria-label={t('frameSent')}
          />
          <figcaption>
            {t('frameSent')}: {frame.width}×{frame.height} {frame.pixel_format}, {frame.received_bytes} B
          </figcaption>
        </figure>
        <div className="ocr-result">
          <p className={`badge badge-${ocr.status}`} data-testid="ocr-status">
            {t(`ocr_${ocr.status}` as StringKey)}
            {ocr.status === 'ok' &&
              ` · ${ocr.lines.length} ${t('lines')} · ${t('confidence')} ${(ocr.mean_confidence * 100).toFixed(0)}%`}
          </p>
          {ocr.text && (
            <pre className="ocr-text" dir={ocr.lang === 'ar' ? 'rtl' : 'ltr'} data-testid="ocr-text">
              {ocr.text}
            </pre>
          )}
          {ocr.status === 'ok' && <NlpInfo t={t} frame={frame} />}
        </div>
      </div>
    </section>
  )
}

function NlpInfo({ t, frame }: Omit<Props, 'preview'>) {
  const { doc_type, entities } = frame.nlp
  const detected = frame.ocr.detected_lang
  return (
    <div className="nlp" data-testid="nlp">
      <p className="row">
        {detected && (
          <span className="chip" data-testid="detected-lang">
            {t('detectedLang')}: {t(`lang_${detected}` as StringKey)}
          </span>
        )}
        <span className="chip" data-testid="doc-type">
          {t('looksLike')}: {t(`doc_${doc_type.label}` as StringKey)}
          {doc_type.label !== 'unknown' && ` (${Math.round(doc_type.confidence * 100)}%)`}
        </span>
      </p>
      {entities.length > 0 && (
        <>
          <h3>{t('keyInfo')}</h3>
          <ul className="entities" data-testid="entities">
            {entities.map((e, i) => (
              <li key={i}>
                <span className="ent-type">{t(`ent_${e.type}` as StringKey)}</span>{' '}
                <bdi>{e.text}</bdi>
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="note">{t('nlpNote')}</p>
    </div>
  )
}
