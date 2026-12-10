import { Activity, BarChart3, FileSearch, Gauge, LayoutDashboard, MessagesSquare, Moon, ShieldCheck, Sun, Terminal, type LucideIcon } from 'lucide-react'
import clsx from 'clsx'
import { Suspense } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import { HelpBot } from './HelpBot'
import { Loading, StatusPill, TopProgress, timeAgo } from './ui'
import { CloudOff, Radio } from 'lucide-react'

const NAV: { to: string; key: 'desk' | 'debate' | 'evidence' | 'integrity' | 'portfolio' | 'judge' | 'calibration'; icon: LucideIcon }[] = [
  { to: '/', key: 'desk', icon: LayoutDashboard },
  { to: '/debate', key: 'debate', icon: MessagesSquare },
  { to: '/evidence', key: 'evidence', icon: FileSearch },
  { to: '/integrity', key: 'integrity', icon: ShieldCheck },
  { to: '/portfolio', key: 'portfolio', icon: BarChart3 },
  { to: '/judge', key: 'judge', icon: Terminal },
  { to: '/calibration', key: 'calibration', icon: Gauge },
]

function Seg<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: { v: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-full border border-line bg-raised p-0.5 text-xs">
      {options.map((o) => (
        <button key={o.v} type="button" aria-pressed={value === o.v} onClick={() => onChange(o.v)}
          className={clsx('rounded-full px-3 py-1 font-medium transition-colors', value === o.v ? 'bg-ink text-bg' : 'text-muted hover:text-ink')}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

function RunChip() {
  const { meta, lang } = useApp()
  const t = useT()
  if (!meta?.run_id) return <StatusPill tone="muted" icon={Activity}>{t.run.connecting}</StatusPill>
  const asOf = meta.data_as_of
    ? new Date(meta.data_as_of.endsWith('Z') ? meta.data_as_of : meta.data_as_of + 'Z').toLocaleTimeString(lang === 'hi' ? 'hi-IN' : 'en-IN', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata', hour12: false })
    : ''
  return (
    <div role="status" aria-live="polite" className="inline-flex items-center gap-2 rounded-full border border-line bg-raised px-3 py-1 text-xs">
      <span className="live-dot h-2 w-2 rounded-full bg-up" aria-hidden="true" />
      <Radio className="h-3.5 w-3.5 text-up" aria-hidden="true" />
      <span className="mono">{t.run.label} #{meta.run_id.replace(/^R/, '')}</span>
      <span className="text-muted">{timeAgo(meta.started_at)} {t.run.ago}</span>
      {asOf && <span className="hidden text-muted sm:inline">{t.run.dataAsOf} {asOf} IST</span>}
    </div>
  )
}

export function Shell() {
  const t = useT()
  const { ticker, setTicker, lang, setLang, mode, setMode, theme, toggleTheme, meta, disclaimer } = useApp()
  const { data: companies } = useAsync((s) => s.getCompanies(), [])
  const snapshot = !!meta && (meta.is_fallback || meta.cached_mode)

  return (
    <div className="min-h-screen md:pl-20">
      <TopProgress />
      <a href="#main" className="skip-link">{t.skip}</a>

      <header className="sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 md:px-8">
          <div className="mr-2 flex items-center gap-2">
            <img src="/favicon.svg" alt="" className="h-7 w-7" />
            <div className="leading-tight">
              <p className="font-heading text-lg font-semibold tracking-tight">SignalDesk</p>
              <p className="hidden text-[11px] text-muted lg:block">{t.tagline}</p>
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <span className="visually-hidden">{t.company}</span>
            <select value={ticker} onChange={(e) => setTicker(e.target.value)} className="mono rounded-full border border-line bg-raised px-3 py-1.5 text-sm">
              {(companies ?? [{ ticker, name: ticker, sector: '' }]).map((c) => <option key={c.ticker} value={c.ticker}>{c.ticker}</option>)}
            </select>
          </label>
          <StatusPill tone="info" icon={ShieldCheck}>{t.paperOnly}</StatusPill>
          <RunChip />
          {snapshot && <span title={t.snapshotHelp}><StatusPill tone="caution" icon={CloudOff}>{t.snapshot}</StatusPill></span>}
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <Seg label={t.mode} value={mode} onChange={setMode} options={[{ v: 'beginner', label: t.beginner }, { v: 'analyst', label: t.analyst }]} />
            <button type="button" onClick={toggleTheme} aria-label={theme === 'dark' ? t.theme.toLight : t.theme.toDark} title={theme === 'dark' ? t.theme.toLight : t.theme.toDark}
              className="grid h-8 w-8 place-items-center rounded-full border border-line bg-raised text-ink hover:border-ink/40">
              {theme === 'dark' ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
            </button>
            <Seg label={t.language} value={lang} onChange={setLang} options={[{ v: 'en', label: t.english }, { v: 'hi', label: t.hindi }]} />
          </div>
        </div>
      </header>

      <nav aria-label="Primary" className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface/95 backdrop-blur md:inset-y-0 md:left-0 md:right-auto md:w-20 md:border-r md:border-t-0">
        <ul className="flex justify-around md:h-full md:flex-col md:items-center md:justify-start md:gap-1 md:pt-20">
          {NAV.map(({ to, key, icon: Icon }) => (
            <li key={to}>
              <NavLink to={to} end={to === '/'} title={t.nav[key]}
                className={({ isActive }) => clsx('flex min-w-11 flex-col items-center gap-0.5 rounded-xl px-2 py-2 text-[10px] md:w-16', isActive ? 'bg-raised text-ink' : 'text-muted hover:text-ink')}>
                <Icon className="h-5 w-5" aria-hidden="true" />
                <span className="max-w-14 truncate">{t.nav[key]}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <main id="main" tabIndex={-1} className="mx-auto max-w-[1400px] px-4 pb-32 pt-6 outline-none md:px-8 md:pb-16">
        <Suspense fallback={<Loading />}>
          <Outlet />
        </Suspense>
      </main>

      <HelpBot />

      <footer className="border-t border-line px-4 pb-24 pt-6 text-center text-xs text-muted md:px-8 md:pb-8">
        <p>{lang === 'hi' ? disclaimer.hi : disclaimer.en}</p>
        <p className="mt-2">
          {t.poweredBy}
          <a href="https://www.gnani.ai" target="_blank" rel="noopener noreferrer" className="font-medium text-info underline">Gnani.ai<span className="visually-hidden"> (opens in a new tab)</span></a>
          {' · '}{t.liveData}
        </p>
      </footer>
    </div>
  )
}
