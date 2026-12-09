import { CheckCircle2, Circle, Loader2 } from 'lucide-react'
import { useT } from '../i18n'
import { STEPS, type RunDiff, type StepEvent, type StepName } from '../models'
import { Chips } from './Evidence'
import { Card, DecisionPill, SectionLabel, StatusPill, pct, timeAgo } from './ui'
import type { RunSummary } from '../models'
import { ArrowRight, XCircle } from 'lucide-react'

export type StepState = Partial<Record<StepName, StepEvent>>

/** Live 6-step stepper. aria-live so screen-reader users hear each step finish. */
export function PipelineStepper({ steps, running }: { steps: StepState; running: boolean }) {
  const t = useT()
  return (
    <ol aria-live="polite" aria-label={t.judge.stepper} className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
      {STEPS.map((name, i) => {
        const ev = steps[name]
        const done = ev?.status === 'done'
        const active = ev?.status === 'running'
        return (
          <li key={name} className="rounded-xl border border-line bg-surface p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-sm font-medium">
                {done ? <CheckCircle2 className="h-4 w-4 text-up" aria-hidden="true" /> : active ? <Loader2 className="h-4 w-4 animate-spin text-info" aria-hidden="true" /> : <Circle className="h-4 w-4 text-muted" aria-hidden="true" />}
                <span className="mono text-xs text-muted">0{i + 1}</span>{t.judge.steps[name]}
              </span>
              <span className="mono text-xs text-muted">{done ? `${ev.ms} ms` : active ? '…' : running ? '' : '-'}</span>
            </div>
            <p className="mt-1 min-h-8 text-xs text-muted">{ev?.detail}</p>
            <span className="visually-hidden">{done ? 'done' : active ? 'running' : 'waiting'}</span>
          </li>
        )
      })}
    </ol>
  )
}

export function RunDiffCard({ diff }: { diff: RunDiff }) {
  const t = useT()
  const moved = Math.abs(diff.delta_pts) >= 0.05
  return (
    <Card className="fade-in" aria-label={t.judge.diff}>
      <SectionLabel n="02">{t.judge.diff}</SectionLabel>
      <div className="mt-4 grid items-center gap-4 sm:grid-cols-[1fr_auto_1fr_auto]">
        <div><p className="text-xs uppercase tracking-wider text-muted">{t.judge.before}</p><p className="mono font-heading text-4xl font-semibold">{pct(diff.prior_p)}</p></div>
        <ArrowRight className="hidden h-6 w-6 text-muted sm:block" aria-hidden="true" />
        <div><p className="text-xs uppercase tracking-wider text-muted">{t.judge.after}</p><p className="mono font-heading text-4xl font-semibold">{pct(diff.posterior_p)}</p></div>
        <StatusPill tone={!moved ? 'muted' : diff.delta_pts > 0 ? 'up' : 'down'} icon={ArrowRight}>
          <span className="mono">{diff.delta_pts > 0 ? '+' : ''}{diff.delta_pts.toFixed(1)} pts</span>
        </StatusPill>
      </div>
      <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2">
        <div>
          <h3 className="mb-2 text-sm font-semibold">{t.judge.gate}</h3>
          <DecisionPill decision={diff.gate_decision} />
          {diff.pending_verification && <p className="mt-2 text-sm text-info">{t.judge.pending}</p>}
          {diff.gate_reasons.length > 0 && <p className="mono mt-2 text-xs text-muted">{diff.gate_reasons.join(', ')}</p>}
        </div>
        <div>
          <h3 className="mb-2 text-sm font-semibold">{t.judge.reasons}</h3>
          <ul className="space-y-2 text-sm">{diff.reasons.map((r, i) => <li key={i}>{r.text} <Chips ids={r.claim_ids} /></li>)}</ul>
        </div>
        {diff.failed_checks.length > 0 && (
          <div className="md:col-span-2">
            <h3 className="mb-2 text-sm font-semibold">{t.judge.failed}</h3>
            <ul className="space-y-1.5 text-sm">{diff.failed_checks.map((f) => <li key={f} className="flex items-start gap-2"><XCircle className="mt-0.5 h-4 w-4 shrink-0 text-down" aria-hidden="true" />{f}</li>)}</ul>
          </div>
        )}
        <div className="md:col-span-2">
          <h3 className="mb-1 text-sm font-semibold">{t.judge.portfolioEffect}</h3>
          <p className="text-sm text-muted">{diff.portfolio_effect}</p>
        </div>
        {diff.log_lines.length > 0 && <pre className="mono md:col-span-2 overflow-x-auto rounded-xl border border-line bg-black p-3 text-xs text-muted">{diff.log_lines.join('\n')}</pre>}
      </div>
    </Card>
  )
}

export function RunHistory({ runs }: { runs: RunSummary[] }) {
  const t = useT()
  if (!runs.length) return <p className="text-sm text-muted">{t.judge.noHistory}</p>
  return (
    <ol className="space-y-2">
      {runs.map((r) => (
        <li key={r.run_id} className="rounded-xl border border-line bg-surface p-3 text-sm">
          <div className="flex items-center justify-between gap-2"><span className="mono">#{r.run_id.replace(/^R/, '')}</span><span className="text-xs text-muted">{timeAgo(r.started_at)} {t.run.ago}</span></div>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
            <span>{r.kind}</span>{r.ticker && <span className="mono">{r.ticker}</span>}
            {r.gate_decision && <DecisionPill decision={r.gate_decision} />}
            {r.delta_pts !== null && r.delta_pts !== undefined && <span className="mono">{r.delta_pts > 0 ? '+' : ''}{r.delta_pts.toFixed(1)} pts</span>}
          </div>
        </li>
      ))}
    </ol>
  )
}

