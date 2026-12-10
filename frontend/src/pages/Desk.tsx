import { ArrowRight, ChevronDown, Lightbulb, MessageCircleQuestion, Minus, TrendingDown, TrendingUp } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Chips, CitationChip, EvidenceScope, useEvidence } from '../components/Evidence'
import { ExplainDrawer } from '../components/ExplainDrawer'
import { IntervalBand, ProbabilityGauge } from '../components/Gauge'
import { Card, ErrorState, Loading, Note, SectionLabel, StatusPill, Term, TextTable, TierBadge, VerificationBadge, pct } from '../components/ui'
import { takePending } from '../help/pending'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { Forecast, PriceSeries } from '../models'

function PriceChart({ ticker, state }: { ticker: string; state: { data: PriceSeries | null; loading: boolean; error: string | null } }) {
  const t = useT()
  const { data, loading, error } = state
  const { view } = useEvidence()
  const rows = useMemo(() => (data ? data.dates.map((d, i) => ({ d, stock: data.stock[i] ?? 0, nifty: data.nifty[i] ?? 0 })) : []), [data])
  const markers = useMemo(() => {
    const dates = new Set(rows.map((r) => r.d))
    return (view?.documents ?? []).filter((d) => d.tier === 1 && d.published_at).map((d) => (d.published_at ?? '').slice(0, 10)).filter((d) => dates.has(d)).slice(0, 6)
  }, [rows, view])
  if (loading) return <Loading rows={1} />
  if (error || !data) return <ErrorState message={error ?? ''} />
  return (
    <div>
      <div className="h-64 w-full" role="img" aria-label={`${ticker} vs NIFTY 50, ${t.desk.chartRebased}`}>
        <ResponsiveContainer>
          <LineChart data={rows} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
            <XAxis dataKey="d" tick={{ fill: '#9A9A9A', fontSize: 11 }} tickFormatter={(v: string) => v.slice(5)} minTickGap={24} />
            <YAxis domain={['auto', 'auto']} tick={{ fill: '#9A9A9A', fontSize: 11 }} width={40} />
            <Tooltip contentStyle={{ background: '#141414', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12 }} />
            <Legend />
            {markers.map((m) => <ReferenceLine key={m} x={m} stroke="#FBBF24" strokeDasharray="3 3" />)}
            <Line type="monotone" dataKey="stock" name={ticker} stroke="#34D399" dot={false} strokeWidth={2} isAnimationActive={false} />
            <Line type="monotone" dataKey="nifty" name="NIFTY 50" stroke="#60A5FA" dot={false} strokeWidth={2} strokeDasharray="4 3" isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-xs text-muted">{t.desk.chartRebased}. {markers.length > 0 && <span className="text-caution">- - -</span>} {markers.length > 0 && t.desk.filingDates}</p>
      <TextTable caption={`${ticker} vs NIFTY 50`} head={['Date', ticker, 'NIFTY 50']} rows={rows.map((r) => [r.d, r.stock, r.nifty])} />
    </div>
  )
}

function pick(en: string[], hi: string[], lang: string): string[] {
  return lang === 'hi' && hi.length === en.length ? hi : en
}

function KeyFacts({ hi }: { hi: Record<string, string> }) {
  const t = useT()
  const { lang } = useApp()
  const { view } = useEvidence()
  const facts = (view?.claims ?? []).filter((c) => c.eligible || c.tier <= 2).slice(0, 6)
  if (!facts.length) return <p className="text-sm text-muted">-</p>
  return (
    <ul className="space-y-3">
      {facts.map((c) => (
        <li key={c.claim_id} className="flex flex-wrap items-start gap-2 text-sm">
          <TierBadge tier={c.tier} />
          <span className="min-w-0 flex-1" lang={lang === 'hi' && hi[c.claim_id] ? 'hi' : 'en'}>{lang === 'hi' ? hi[c.claim_id] ?? c.fact : c.fact}</span>
          <CitationChip claimId={c.claim_id} />
          <span className="visually-hidden">{t.desk.sections.facts}</span>
        </li>
      ))}
    </ul>
  )
}

function Hero({ f, live, onExplain }: { f: Forecast; live: PriceSeries['live'] | undefined; onExplain: () => void }) {
  const t = useT()
  const { lang, mode } = useApp()
  const lean = f.posterior_p >= 0.53 ? 'up' : f.posterior_p <= 0.47 ? 'down' : 'flat'
  const delta = Math.round((f.posterior_p - f.prior_p) * 100)
  return (
    <Card className="fade-in">
      <SectionLabel n="01">{t.desk.sections.forecast}</SectionLabel>
      <div className="mt-4 grid items-center gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div>
          <p className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <StatusPill tone={lean === 'up' ? 'up' : lean === 'down' ? 'down' : 'muted'} icon={lean === 'up' ? TrendingUp : lean === 'down' ? TrendingDown : Minus}>{t.desk.lean[lean]}</StatusPill>
            <span className="text-muted">{t.desk.leanHelp}</span>
          </p>
          <h1 className="font-heading text-3xl font-semibold leading-tight sm:text-4xl">{lang === 'hi' ? f.headline_hi : f.headline}</h1>
          <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
            <span className="rounded-full border border-line bg-raised px-3 py-1">{t.desk.confidence}: <strong className="capitalize">{f.confidence}</strong></span>
            <span className="text-muted">{t.desk.asOf} <time className="mono" dateTime={f.as_of}>{new Date(f.as_of.endsWith('Z') || f.as_of.includes('+') ? f.as_of : f.as_of + 'Z').toLocaleString(lang === 'hi' ? 'hi-IN' : 'en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })} IST</time></span>
          </div>
          {live && (
            <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm" title={live.source}>
              <span className="text-muted">{t.desk.live}</span>
              <span className="mono text-lg font-semibold">₹{live.price.toFixed(2)}</span>
              <span className={`mono ${live.change_pct >= 0 ? 'text-up' : 'text-down'}`}><span aria-hidden="true">{live.change_pct >= 0 ? '▲' : '▼'}</span> {live.change_pct >= 0 ? '+' : ''}{live.change_pct.toFixed(2)}%</span>
              <span className="text-xs text-muted">NSE · {live.as_of.slice(11, 16)} IST</span>
            </p>
          )}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <VerificationBadge verified={f.verified_claims} drafted={f.drafted_claims} dropped={f.dropped_claims} />
            <button type="button" onClick={onExplain} className="inline-flex items-center gap-2 rounded-full bg-ink px-4 py-2 text-sm font-semibold text-bg hover:bg-ink/90">
              <Lightbulb className="h-4 w-4" aria-hidden="true" />{t.desk.explain}
            </button>
          </div>
          {mode === 'analyst' && (
            <p className="mono mt-4 text-sm text-muted">
              {t.desk.prior} {pct(f.prior_p, 1)} <ArrowRight className="inline h-3.5 w-3.5" aria-hidden="true" /> {t.desk.posterior} {pct(f.posterior_p, 1)} ({delta >= 0 ? '+' : ''}{delta} pts)
            </p>
          )}
        </div>
        <div>
          <ProbabilityGauge p={f.posterior_p} low={f.interval_low} high={f.interval_high} />
          <p className="mt-3 text-center text-sm text-muted"><Term tip={t.desk.interval}>{t.desk.interval}</Term>: <span className="mono text-ink">{pct(f.interval_low)} - {pct(f.interval_high)}</span></p>
          <div className="mt-4"><IntervalBand prior={f.prior_p} posterior={f.posterior_p} low={f.interval_low} high={f.interval_high} /></div>
        </div>
      </div>
    </Card>
  )
}

function Body({ f }: { f: Forecast }) {
  const t = useT()
  const { lang, mode } = useApp()
  const prices = useAsync((s) => s.getPrices(f.ticker), [f.ticker])
  const [drawer, setDrawer] = useState(() => takePending('explain:') !== null)
  useEffect(() => {
    const open = () => setDrawer(true)
    window.addEventListener('sd:explain', open)
    return () => window.removeEventListener('sd:explain', open)
  }, [])
  const cols = [
    { key: 'why_work', title: t.desk.why_work, icon: TrendingUp, tone: 'text-up', items: pick(f.why_work, f.why_work_hi, lang) },
    { key: 'why_fail', title: t.desk.why_fail, icon: TrendingDown, tone: 'text-down', items: pick(f.why_fail, f.why_fail_hi, lang) },
    { key: 'change_mind', title: t.desk.change_mind, icon: MessageCircleQuestion, tone: 'text-info', items: pick(f.change_mind, f.change_mind_hi, lang) },
  ] as const
  return (
    <div className="space-y-6">
      <Hero f={f} live={prices.data?.live ?? undefined} onExplain={() => setDrawer(true)} />
      <Card>
        <SectionLabel n="02">{t.desk.sections.thesis}</SectionLabel>
        {f.thesis ? (
          <p className="mt-3 text-lg leading-relaxed" lang={lang === 'hi' ? 'hi' : 'en'}>
            {lang === 'hi' ? f.thesis_hi || f.explain_hi : f.thesis} <Chips ids={f.thesis_citations} />
          </p>
        ) : <div className="mt-3"><Note tone="caution">{t.desk.noThesis}</Note></div>}
        {mode === 'analyst' && (
          <div className="mt-4">
            <h3 className="mb-2 text-sm font-medium text-muted">{t.desk.shifts}</h3>
            {f.shifts.length === 0 ? <p className="text-sm text-muted">{t.desk.noShifts}</p> : (
              <ul className="space-y-2 text-sm">
                {f.shifts.map((s, i) => (
                  <li key={i} className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2">
                    <span className="mono w-28 shrink-0 text-xs"><span className="text-muted">raw</span> {s.raw_delta.toFixed(2)} <ArrowRight className="inline h-3 w-3" aria-hidden="true" /> <span className={s.clamped_delta >= 0 ? 'text-up' : 'text-down'}>{s.clamped_delta >= 0 ? '+' : ''}{s.clamped_delta.toFixed(2)}</span></span>
                    <span className="min-w-0 flex-1">{s.reason}</span><Chips ids={s.claim_ids} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Card>
      <details key={mode} open={mode === 'analyst'} className="group rounded-card border border-line bg-surface">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-4 text-base font-semibold hover:bg-raised/50">
          <span>{t.desk.details}</span>
          <ChevronDown className="h-5 w-5 text-muted transition-transform group-open:rotate-180" aria-hidden="true" />
        </summary>
        <div className="space-y-6 p-5 pt-1">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {cols.map(({ key, title, icon: Icon, tone, items }) => (
          <Card key={key}>
            <h2 className={`flex items-center gap-2 text-base font-semibold ${tone}`}><Icon className="h-4 w-4" aria-hidden="true" />{title}</h2>
            {items.length === 0 ? <p className="mt-3 text-sm text-muted">-</p> : <ul className="mt-3 list-disc space-y-2 pl-5 text-sm">{items.map((x) => <li key={x}>{x}</li>)}</ul>}
          </Card>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card><SectionLabel n="03">{t.desk.sections.chart}</SectionLabel><div className="mt-4"><PriceChart ticker={f.ticker} state={prices} /></div></Card>
        <Card><SectionLabel n="04">{t.desk.sections.facts}</SectionLabel><div className="mt-4"><KeyFacts hi={f.facts_hi} /></div></Card>
      </div>
        </div>
      </details>
      <ExplainDrawer open={drawer} onClose={() => setDrawer(false)} forecast={f} />
    </div>
  )
}

export default function Desk() {
  const { ticker } = useApp()
  const { data, loading, error, reload } = useAsync((s) => s.getForecast(ticker), [ticker])
  return (
    <EvidenceScope>
      {loading && !data ? <Loading rows={3} /> : error || !data ? <ErrorState message={error ?? ''} onRetry={reload} /> : <Body f={data} />}
    </EvidenceScope>
  )
}
