import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { I18nProvider, type Lang } from '../i18n'
import type { RunMeta } from '../models'

export type Mode = 'beginner' | 'analyst'
export type Theme = 'dark' | 'light'
export const DEFAULT_TICKER = 'HDFCBANK'

interface AppState {
  ticker: string
  setTicker: (t: string) => void
  lang: Lang
  setLang: (l: Lang) => void
  mode: Mode
  setMode: (m: Mode) => void
  theme: Theme
  toggleTheme: () => void
  meta: RunMeta | null
  reportMeta: (m: RunMeta) => void
  /** Bumped after a Judge Console rerun so every page refetches. */
  version: number
  bump: () => void
  disclaimer: { en: string; hi: string }
  reportDisclaimer: (en: string, hi: string) => void
}

// Static backup copy of the backend disclaimer, used until the first API response arrives.
const BACKUP = {
  en: 'Education and research only. Not investment advice. Paper trades only. Markets carry risk and you can lose money.',
  hi: 'केवल शिक्षा और शोध के लिए। यह निवेश सलाह नहीं है। केवल पेपर ट्रेड। बाज़ार में जोखिम होता है और आप पैसे खो सकते हैं।',
}

const Ctx = createContext<AppState | null>(null)

const stored = <T extends string>(key: string, fallback: T, allowed: readonly T[]): T => {
  try {
    const v = localStorage.getItem(key) as T | null
    return v && allowed.includes(v) ? v : fallback
  } catch {
    return fallback
  }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [ticker, setTicker] = useState(DEFAULT_TICKER)
  const [lang, setLangState] = useState<Lang>(() => stored<Lang>('sd-lang', 'en', ['en', 'hi']))
  const [mode, setModeState] = useState<Mode>(() => stored<Mode>('sd-mode', 'beginner', ['beginner', 'analyst']))
  const [theme, setThemeState] = useState<Theme>(() => (document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'))
  const [meta, setMeta] = useState<RunMeta | null>(null)
  const [version, setVersion] = useState(0)
  const [disclaimer, setDisclaimer] = useState(BACKUP)

  const setLang = useCallback((l: Lang) => {
    setLangState(l)
    try { localStorage.setItem('sd-lang', l) } catch { /* private mode */ }
  }, [])
  const setMode = useCallback((m: Mode) => {
    setModeState(m)
    try { localStorage.setItem('sd-mode', m) } catch { /* private mode */ }
  }, [])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.querySelector('meta[name=theme-color]')?.setAttribute('content', theme === 'light' ? '#FAFAF8' : '#050505')
  }, [theme])
  const toggleTheme = useCallback(() => {
    setThemeState((t) => {
      const n: Theme = t === 'dark' ? 'light' : 'dark'
      try { localStorage.setItem('sd-theme', n) } catch { /* private mode */ }
      return n
    })
  }, [])
  useEffect(() => { document.documentElement.lang = lang === 'hi' ? 'hi' : 'en' }, [lang])

  const value = useMemo<AppState>(
    () => ({
      ticker, setTicker, lang, setLang, mode, setMode, theme, toggleTheme, meta,
      reportMeta: (m) => setMeta((old) => (old && old.run_id === m.run_id && old.is_fallback === m.is_fallback && old.cached_mode === m.cached_mode ? old : m)),
      version, bump: () => setVersion((v) => v + 1), disclaimer,
      reportDisclaimer: (en, h) => setDisclaimer((d) => (d.en === en && d.hi === h ? d : { en, hi: h })),
    }),
    [ticker, lang, setLang, mode, setMode, theme, toggleTheme, meta, version, disclaimer],
  )
  return (
    <Ctx.Provider value={value}>
      <I18nProvider lang={lang}>{children}</I18nProvider>
    </Ctx.Provider>
  )
}

export function useApp(): AppState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useApp must be used inside AppProvider')
  return v
}
