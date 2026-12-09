import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { Card, ErrorState, Loading, Note, SectionLabel, Term, TextTable, pct } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { Calibration } from '../models'

function Body({ c }: { c: Calibration }) {
  const t = useT()
  const pts = c.bins.map((b) => ({ x: b.mean_predicted * 100, y: b.observed_freq * 100, n: b.count }))
  const diag = [{ x: 0, y: 0 }, { x: 100, y: 100 }]
  const stats: [string, string][] = [
    [t.calibration.brier, c.brier.toFixed(4)], [t.calibration.naive, c.naive_brier.toFixed(2)], [t.calibration.hit, pct(c.hit_rate, 1)], [t.calibration.n, String(c.n_predictions)],
  ]
  return (
    <div className="space-y-6">
      <Note>{t.calibration.explainer} {t.calibration.scope}</Note>
      <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {stats.map(([k, v], i) => (
          <div key={k} className="card p-4">
            <dt className="text-xs uppercase tracking-wider text-muted">{i === 0 ? <Term tip="Lower is better. 0.25 is what you get by always saying 50%.">{k}</Term> : k}</dt>
            <dd className="mono mt-1 font-heading text-3xl font-semibold">{v}</dd>
          </div>
        ))}
      </dl>
      <Card>
        <SectionLabel n="01">{t.calibration.reliability}</SectionLabel>
        <div className="mt-4 h-72" role="img" aria-label={`${t.calibration.reliability}: ${t.calibration.predicted} vs ${t.calibration.observed}`}>
          <ResponsiveContainer>
            <ScatterChart margin={{ left: 0, right: 16, top: 8, bottom: 8 }}>
              <CartesianGrid stroke="rgba(255,255,255,0.06)" />
              <XAxis type="number" dataKey="x" domain={[0, 100]} unit="%" name={t.calibration.predicted} tick={{ fill: '#9A9A9A', fontSize: 11 }} />
              <YAxis type="number" dataKey="y" domain={[0, 100]} unit="%" name={t.calibration.observed} tick={{ fill: '#9A9A9A', fontSize: 11 }} width={44} />
              <ZAxis dataKey="n" range={[60, 260]} name="n" />
              <Tooltip contentStyle={{ background: '#141414', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12 }} />
              <Scatter data={pts} fill="#34D399" isAnimationActive={false} />
              <Scatter data={diag} line={{ stroke: '#9A9A9A', strokeDasharray: '4 4' }} shape={() => <g />} isAnimationActive={false} legendType="none" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
        <TextTable caption={t.calibration.reliability} head={[t.calibration.predicted, t.calibration.observed, 'n']} rows={c.bins.map((b) => [pct(b.mean_predicted, 1), pct(b.observed_freq, 1), b.count])} />
      </Card>
      <Card>
        <SectionLabel n="02">{t.calibration.past}</SectionLabel>
        <div tabIndex={0} role="region" aria-label={t.calibration.past} className="mt-4 max-h-96 overflow-auto rounded-xl border border-line">
          <table className="w-full text-left text-sm">
            <caption className="visually-hidden">{t.calibration.past}</caption>
            <thead className="sticky top-0 bg-raised text-xs text-muted"><tr>{['Date', 'Ticker', t.calibration.predicted, t.calibration.outcome].map((h) => <th key={h} scope="col" className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
            <tbody>{c.past.map((r) => <tr key={r.ticker + r.date} className="border-t border-line"><td className="mono px-3 py-2">{r.date}</td><td className="mono px-3 py-2">{r.ticker}</td><td className="mono px-3 py-2">{pct(r.predicted_p, 1)}</td><td className="px-3 py-2">{r.outcome ? 'Yes' : 'No'}</td></tr>)}</tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted">{c.note}</p>
      </Card>
    </div>
  )
}

export default function CalibrationPage() {
  const t = useT()
  const { data, loading, error, reload } = useAsync((s) => s.getCalibration(), [])
  return (
    <>
      <h1 className="mb-5 font-heading text-3xl font-semibold">{t.nav.calibration}</h1>
      {loading && !data ? <Loading rows={3} /> : error || !data ? <ErrorState message={error ?? ''} onRetry={reload} /> : <Body c={data} />}
    </>
  )
}
