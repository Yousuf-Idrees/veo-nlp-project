import { useCallback, useEffect, useState } from 'react'
import { STRINGS, type StringKey } from './i18n/strings'
import { Home } from './pages/Home'
import type { Lang } from './types/api'

const LANG_KEY = 'veo.lang'

function initialLang(): Lang {
  try {
    return localStorage.getItem(LANG_KEY) === 'ar' ? 'ar' : 'en'
  } catch {
    return 'en'
  }
}

export default function App() {
  const [lang, setLang] = useState<Lang>(initialLang)
  const t = useCallback((k: StringKey) => STRINGS[lang][k], [lang])

  // Whole page switches direction: Arabic is right-to-left.
  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
    try {
      localStorage.setItem(LANG_KEY, lang)
    } catch {
      // storage unavailable: language just isn't remembered
    }
  }, [lang])

  return (
    <>
      <header className="header">
        <div>
          <h1>{t('title')}</h1>
          <p className="subtitle">{t('subtitle')}</p>
        </div>
        <button className="secondary" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>
          {t('language')}
        </button>
      </header>
      <Home t={t} lang={lang} />
    </>
  )
}
