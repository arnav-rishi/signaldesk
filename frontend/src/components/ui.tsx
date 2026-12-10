import { AlertTriangle, CheckCircle2, CircleHelp, Clock, Info, ShieldAlert, ShieldCheck, XCircle, type LucideIcon } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import clsx from 'clsx'
import { useT } from '../i18n'
import { useInflight } from '../hooks/progress'
import { Mascot } from './Mascot'

export function SectionLabel({ n, children }: { n: string; children: ReactNode }) {
  return (
    <div className="section-label">
      <span className="mono rounded-full border border-line bg-raised px-2 py-0.5 text-[10px] text-ink" aria-hidden="true">{n}</span>
      <span>{children}</span>
    </div>
  )
}

export const Card = ({ className, children, ...rest }: { className?: string; children: ReactNode } & React.HTMLAttributes<HTMLElement>) => (
  <section className={clsx('card p-5', className)} {...rest}>{children}</section>
)

export type Tone = 'up' | 'down' | 'caution' | 'info' | 'muted'
const toneClass: Record<Tone, string> = {
  up: 'text-up border-up/40 bg-up/10',
  down: 'text-down border-down/40 bg-down/10',
  caution: 'text-caution border-caution/40 bg-caution/10',
  info: 'text-info border-info/40 bg-info/10',
  muted: 'text-muted border-line bg-raised',
}

/** Status is never colour alone: every pill carries an icon AND a text label. */
export function StatusPill({ tone, icon: Icon, children, className }: { tone: Tone; icon: LucideIcon; children: ReactNode; className?: string }) {
  return (
    <span className={clsx('inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium', toneClass[tone], className)}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      {children}
    </span>
  )
}

export function StateBadge({ state }: { state: 'pass' | 'warn' | 'fail' }) {
  const t = useT()
  const map = { pass: ['up', CheckCircle2], warn: ['caution', AlertTriangle], fail: ['down', XCircle] } as const
  const [tone, icon] = map[state]
  return <StatusPill tone={tone} icon={icon}>{t.status[state]}</StatusPill>
}

export function DecisionPill({ decision }: { decision: string }) {
  const t = useT()
  const d = decision as 'accepted' | 'quarantined' | 'sanitised' | 'pending'
  const map = { accepted: ['up', ShieldCheck], quarantined: ['down', ShieldAlert], sanitised: ['caution', ShieldAlert], pending: ['info', Clock] } as const
  const [tone, icon] = map[d] ?? ['muted', CircleHelp]
  return <StatusPill tone={tone} icon={icon}>{t.judge.decision[d] ?? decision}</StatusPill>
}

export function TierBadge({ tier }: { tier: number }) {
  const t = useT()
  const tone: Tone = tier === 1 ? 'up' : tier === 2 ? 'info' : tier === 3 ? 'caution' : 'muted'
  const label = t.integrity.tier[tier as 1 | 2 | 3 | 4]
  return (
    <span title={label} className={clsx('mono inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px]', toneClass[tone])}>
      <span aria-hidden="true">T{tier}</span>
      <span className="visually-hidden">{t.tierLabel} {tier}: {label}</span>
    </span>
  )
}

export function VerificationBadge({ verified, drafted, dropped }: { verified: number; drafted: number; dropped: string[] }) {
  const t = useT()
  const id = useId()
  const [open, setOpen] = useState(false)
  const complete = drafted > 0 && verified >= drafted
  return (
    <div className="relative inline-block">
      <button
        type="button"
        aria-describedby={id}
        aria-expanded={open}
        onClick={() => setOpen(true)}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}
        className="rounded-full"
      >
        <StatusPill tone={complete ? 'up' : 'caution'} icon={complete ? ShieldCheck : AlertTriangle}>
          <span className="mono">{t.desk.verifiedFmt.replace('{v}', String(verified)).replace('{d}', String(drafted))}</span>
        </StatusPill>
      </button>
      <div id={id} role="tooltip" hidden={!open} className="card-raised absolute left-0 top-full z-20 mt-2 w-80 max-w-[85vw] p-3 text-xs text-muted shadow-xl">
        <p className="mb-1 font-medium text-ink">{t.desk.droppedTitle}</p>
        {dropped.length === 0 ? <p>{t.desk.noneDropped}</p> : <ul className="list-disc space-y-1 pl-4">{dropped.slice(0, 6).map((d) => <li key={d}>{d}</li>)}</ul>}
      </div>
    </div>
  )
}

/** Hover/focus/tap tooltip for jargon. */
export function Term({ children, tip }: { children: ReactNode; tip: string }) {
  const id = useId()
  const [open, setOpen] = useState(false)
  return (
    <span className="relative inline-block">
      <button type="button" aria-describedby={id} onClick={() => setOpen(true)} onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)} onBlur={() => setOpen(false)}
        onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}
        className="cursor-help border-b border-dotted border-muted text-inherit">
        {children}
      </button>
      <span id={id} role="tooltip" hidden={!open} className="card-raised absolute left-0 top-full z-20 mt-1 w-64 max-w-[80vw] p-2.5 text-xs font-normal normal-case tracking-normal text-ink shadow-xl">{tip}</span>
    </span>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={clsx('animate-pulse rounded-xl bg-raised', className)} />
}

/** Thin bar across the very top of the page. It moves only while real requests are in flight. */
export function TopProgress() {
  const n = useInflight()
  const [w, setW] = useState(0)
  const [show, setShow] = useState(false)
  useEffect(() => {
    if (n > 0) {
      setShow(true)
      setW((p) => (p < 12 ? 12 : p))
      const id = setInterval(() => setW((p) => p + (92 - p) * 0.12), 300)
      return () => clearInterval(id)
    }
    setW(100)
    const id = setTimeout(() => { setShow(false); setW(0) }, 450)
    return () => clearTimeout(id)
  }, [n])
  return (
    <div aria-hidden="true" className={clsx('pointer-events-none fixed inset-x-0 top-0 z-[60] h-1 transition-opacity duration-300', show ? 'opacity-100' : 'opacity-0')}>
      <div className="h-1 bg-up transition-[width] duration-300 ease-out" style={{ width: `${w}%` }} />
    </div>
  )
}

/** Loading state that says what is happening and for how long, so a slow first load never looks stale or broken. */
export function Loading({ rows = 3 }: { rows?: number }) {
  const t = useT()
  const [secs, setSecs] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setSecs((s) => s + 1), 1000)
    return () => clearInterval(id)
  }, [])
  const stage = secs < 4 ? t.loadStage.one : secs < 10 ? t.loadStage.two : t.loadStage.three
  const pct = Math.min(94, Math.round(100 * (1 - Math.exp(-secs / 9))))
  return (
    <div role="status" aria-live="polite" className="space-y-4">
      <div className="card p-4">
        <div className="flex items-center gap-3">
          <Mascot size={40} mood="think" />
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium">{stage}</p>
            <div role="progressbar" aria-label={t.loading} aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} className="mt-2 h-2 overflow-hidden rounded-full bg-raised">
              <div className="h-2 rounded-full bg-up transition-[width] duration-700" style={{ width: `${pct}%` }} />
            </div>
          </div>
          <span className="mono shrink-0 text-xs text-muted">{secs}s</span>
        </div>
        {secs >= 10 && <p className="mt-3 text-xs text-muted">{t.loadStage.wake}</p>}
      </div>
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-24" />)}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const t = useT()
  return (
    <div role="alert" className="card flex flex-wrap items-center gap-3 p-5">
      <StatusPill tone="down" icon={XCircle}>{t.error}</StatusPill>
      <p className="text-sm text-muted">{message}</p>
      {onRetry && <button type="button" onClick={onRetry} className="rounded-full border border-line bg-raised px-3 py-1 text-sm hover:border-ink/40">{t.retry}</button>}
    </div>
  )
}

export function Note({ children, tone = 'info' }: { children: ReactNode; tone?: Tone }) {
  return (
    <p className={clsx('flex items-start gap-2 rounded-xl border px-3 py-2 text-sm', toneClass[tone])}>
      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="text-ink/90">{children}</span>
    </p>
  )
}

/** Native <dialog>: focus trap, Esc to close and aria-modal for free. */
export function Modal({ open, onClose, title, children, side = false }: { open: boolean; onClose: () => void; title: string; children: ReactNode; side?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  const t = useT()
  const titleId = useId()
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(e) => { if (e.target === ref.current) onClose() }}
      className={clsx('m-0 max-h-screen bg-transparent p-0 text-ink backdrop:bg-black/70', side ? 'ml-auto h-screen w-full max-w-lg' : 'mx-auto my-auto w-full max-w-2xl')}
    >
      <div className={clsx('card-raised flex max-h-screen flex-col overflow-hidden', side ? 'h-screen rounded-none rounded-l-card' : 'max-h-[85vh]')}>
        <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3">
          <h2 id={titleId} className="text-lg font-semibold">{title}</h2>
          <button type="button" onClick={onClose} className="rounded-full border border-line px-3 py-1 text-sm hover:border-ink/40">{t.close}</button>
        </header>
        <div className="overflow-y-auto p-5">{open && children}</div>
      </div>
    </dialog>
  )
}

/** Every chart gets a text equivalent: a real table, collapsed by default. */
export function TextTable({ caption, head, rows }: { caption: string; head: string[]; rows: (string | number)[][] }) {
  const t = useT()
  return (
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer text-muted hover:text-ink">{t.textTable}: {caption}</summary>
      <div tabIndex={0} role="region" aria-label={caption} className="mt-2 max-h-64 overflow-auto rounded-xl border border-line">
        <table className="w-full text-left text-xs">
          <caption className="visually-hidden">{caption}</caption>
          <thead className="sticky top-0 bg-raised"><tr>{head.map((h) => <th key={h} scope="col" className="px-3 py-2 font-medium text-muted">{h}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="mono px-3 py-1.5">{c}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </details>
  )
}

export const pct = (p: number, digits = 0) => `${(p * 100).toFixed(digits)}%`
export function timeAgo(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return ''
  const ms = now - new Date(iso.endsWith('Z') || iso.includes('+') ? iso : iso + 'Z').getTime()
  const m = Math.max(0, Math.round(ms / 60000))
  if (m < 1) return '<1 min'
  if (m < 60) return `${m} min`
  const h = Math.round(m / 60)
  return h < 48 ? `${h} h` : `${Math.round(h / 24)} d`
}
