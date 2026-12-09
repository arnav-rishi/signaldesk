import { useState } from 'react'
import { CheckCircle2, XCircle } from 'lucide-react'
import { LimitMeter, StressChart } from '../components/Risk'
import { Card, ErrorState, Loading, Note, SectionLabel, StatusPill, TextTable, pct } from '../components/ui'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { getSource } from '../api/source'
import { useT } from '../i18n'
import type { Portfolio, TradeCheck } from '../models'

function Ticket() {
  const t = useT()
  const { data: companies } = useAsync((s) => s.getCompanies(), [])
  const tickers = (companies ?? []).map((c) => c.ticker)
  const { ticker } = useApp()
  const [sym, setSym] = useState(ticker)
  const [action, setAction] = useState<'add' | 'reduce'>('add')
  const [w, setW] = useState('2')
  const [res, setRes] = useState<TradeCheck | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const field = 'mt-1 w-full rounded-xl border border-line bg-raised px-3 py-2 text-sm'
  const run = async () => {
    setBusy(true); setErr(null)
    try {
      const src = await getSource()
      setRes((await src.checkTrade({ ticker: sym, action, weight_pct: Number(w) })).data)
    } catch (e) { setErr(e instanceof Error ? e.message : 'Error'); setRes(null) } finally { setBusy(false) }
  }
  return (
    <form onSubmit={(e) => { e.preventDefault(); void run() }} className="space-y-3" aria-label={t.portfolio.ticket}>
      <p className="rounded-xl border border-info/40 bg-info/10 px-3 py-1.5 text-sm font-medium text-info">{t.portfolio.ticketNote}</p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="text-sm text-muted">{t.company}<select className={field} value={sym} onChange={(e) => setSym(e.target.value)}>{(tickers.length ? tickers : [sym]).map((x) => <option key={x}>{x}</option>)}</select></label>
        <label className="text-sm text-muted">{t.portfolio.action}<select className={field} value={action} onChange={(e) => setAction(e.target.value as 'add' | 'reduce')}><option value="add">{t.portfolio.add}</option><option value="reduce">{t.portfolio.reduce}</option></select></label>
        <label className="text-sm text-muted sm:col-span-2">{t.portfolio.weightPct}<input className={field + ' mono'} type="number" min="0.1" max="100" step="0.1" value={w} onChange={(e) => setW(e.target.value)} required /></label>
      </div>
      <button type="submit" disabled={busy} className="rounded-full bg-ink px-5 py-2 text-sm font-semibold text-bg disabled:opacity-50">{busy ? t.loading : t.portfolio.check}</button>
      <div aria-live="polite">
        {err && <Note tone="down">{err}</Note>}
        {res && (
          <div className="space-y-2">
            <StatusPill tone={res.allowed ? 'up' : 'down'} icon={res.allowed ? CheckCircle2 : XCircle}>{res.allowed ? t.portfolio.allowed : t.portfolio.blocked}</StatusPill>
            <ul className="list-disc space-y-1 pl-5 text-sm text-muted">{res.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          </div>
        )}
      </div>
    </form>
  )
}

function Body({ p }: { p: Portfolio }) {
  const t = useT()
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <SectionLabel n="01">{t.portfolio.positions}</SectionLabel>
          {p.positions.length === 0 ? <p className="mt-4 text-sm text-muted">{t.portfolio.none}</p> : (
            <div tabIndex={0} role="region" aria-label={t.portfolio.positions} className="mt-4 overflow-x-auto rounded-xl border border-line">
              <table className="w-full min-w-[560px] text-left text-sm">
                <caption className="visually-hidden">{t.portfolio.positions}</caption>
                <thead className="bg-raised text-xs text-muted"><tr>{['Ticker', t.portfolio.sector, t.portfolio.weight, t.portfolio.qty, t.portfolio.entry, t.portfolio.last, t.portfolio.pnl].map((h) => <th key={h} scope="col" className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
                <tbody>
                  {p.positions.map((x) => (
                    <tr key={x.ticker} className="border-t border-line">
                      <th scope="row" className="mono px-3 py-2 font-medium">{x.ticker}</th><td className="px-3 py-2">{x.sector}</td>
                      <td className="mono px-3 py-2">{pct(x.weight, 1)}</td><td className="mono px-3 py-2">{x.qty}</td>
                      <td className="mono px-3 py-2">{x.entry_price.toFixed(2)}</td><td className="mono px-3 py-2">{x.last_price.toFixed(2)}</td>
                      <td className={`mono px-3 py-2 ${x.pnl_pct >= 0 ? 'text-up' : 'text-down'}`}><span aria-hidden="true">{x.pnl_pct >= 0 ? '▲' : '▼'}</span> {x.pnl_pct.toFixed(2)}%<span className="visually-hidden"> {x.pnl_pct >= 0 ? t.status.up : t.status.down}</span></td>
                    </tr>
                  ))}
                  <tr className="border-t border-line bg-raised/50"><th scope="row" className="px-3 py-2 font-medium">{t.portfolio.cash}</th><td className="px-3 py-2" /><td className="mono px-3 py-2">{pct(p.cash_weight, 1)}</td><td colSpan={4} /></tr>
                </tbody>
              </table>
            </div>
          )}
          {p.sizing_notes.map((n) => <p key={n} className="mt-3 text-xs text-muted">{n}</p>)}
        </Card>
        <Card><SectionLabel n="02">{t.portfolio.ticket}</SectionLabel><div className="mt-4"><Ticket /></div></Card>
      </div>
      <Card>
        <SectionLabel n="03">{t.portfolio.limits}</SectionLabel>
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{p.limits.map((l) => <LimitMeter key={l.name} limit={l} inverse={l.name.toLowerCase().includes('cash')} />)}</div>
        <TextTable caption={t.portfolio.limits} head={['Limit', 'Current', 'Limit', 'State']} rows={p.limits.map((l) => [l.name, `${l.current}${l.unit}`, `${l.limit}${l.unit}`, l.state])} />
      </Card>
      <Card><SectionLabel n="04">{t.portfolio.stress}</SectionLabel><div className="mt-4"><StressChart scenarios={p.stress} /></div></Card>
    </div>
  )
}

export default function PortfolioPage() {
  const t = useT()
  const { data, loading, error, reload } = useAsync((s) => s.getPortfolio(), [])
  return (
    <>
      <h1 className="mb-5 font-heading text-3xl font-semibold">{t.nav.portfolio}</h1>
      {loading && !data ? <Loading rows={3} /> : error || !data ? <ErrorState message={error ?? ''} onRetry={reload} /> : <Body p={data} />}
    </>
  )
}
