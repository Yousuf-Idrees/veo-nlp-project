import type { BackendStatus } from '../hooks/useBackendStatus'
import type { StringKey } from '../i18n/strings'

interface Props {
  t: (k: StringKey) => string
  backend: BackendStatus
}

export function StatusBar({ t, backend }: Props) {
  const label = backend === 'online' ? t('online') : backend === 'offline' ? t('offline') : t('checking')
  return (
    <div className="status-bar" role="status">
      <span className={`pill pill-${backend}`}>
        {t('backend')}: {label}
      </span>
      {/* No device link exists yet; shown as not connected rather than faked. */}
      <span className="pill pill-offline" title={t('esp32NotBuilt')}>
        {t('esp32')}: {t('esp32NotBuilt')}
      </span>
    </div>
  )
}
