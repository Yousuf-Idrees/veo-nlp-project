import type { StringKey } from '../i18n/strings'

interface Props {
  t: (k: StringKey) => string
  message: string
  onRetry?: () => void
  onDismiss: () => void
}

export function ErrorBanner({ t, message, onRetry, onDismiss }: Props) {
  return (
    <div className="error-banner" role="alert" data-testid="error">
      <span>{message}</span>
      <span className="row">
        {onRetry && <button onClick={onRetry}>{t('retry')}</button>}
        <button className="secondary" onClick={onDismiss}>
          {t('dismiss')}
        </button>
      </span>
    </div>
  )
}
