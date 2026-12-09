import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { RiskLimit, StressScenario } from '../models'
import { useT } from '../i18n'
import { StateBadge, TextTable } from './ui'

export function LimitMeter({ limit, inverse = false }: { limit: RiskLimit; inverse?: boolean }) {
  // inverse = "at least" limits (cash): the bar fills toward the minimum instead of toward a ceiling.
  const max = Math.max(limit.limit * 1.6, limit.current * 1.1, 1)
  const color = limit.state === 'pass' ? 'bg-up' : limit.state === 'warn' ? 'bg-caution' : 'bg-down'
  return (
    <div className="rounded-xl border border-line bg-surface p-4">
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="text-sm font-medium">{limit.name}</span><StateBadge state={limit.state as 'pass' | 'warn' | 'fail'} />
      </div>
      <div className="relative h-2.5 rounded-full bg-raised" role="meter" aria-label={limit.name} aria-valuemin={0} aria-valuemax={max} aria-valuenow={limit.current} aria-valuetext={`${limit.current}${limit.unit} ${inverse ? 'minimum' : 'limit'} ${limit.limit}${limit.unit}`}>
        <div className={`h-2.5 rounded-full ${color}`} style={{ width: `${(limit.current / max) * 100}%` }} />
        <div className="absolute -top-1 h-4.5 w-0.5 bg-ink" style={{ left: `${(limit.limit / max) * 100}%`, height: '1.1rem' }} aria-hidden="true" />
      </div>
      <p className="mono mt-2 text-xs text-muted">{limit.current.toFixed(1)}{limit.unit} <span aria-hidden="true">/</span> <span className="visually-hidden">{inverse ? 'minimum' : 'limit'}</span> {limit.limit.toFixed(0)}{limit.unit}</p>
    </div>
  )
}

export function StressChart({ scenarios }: { scenarios: StressScenario[] }) {
  const t = useT()
  return (
    <div>
      <div className="h-64" role="img" aria-label={t.portfolio.stress}>
        <ResponsiveContainer>
          <BarChart data={scenarios} layout="vertical" margin={{ left: 8, right: 24 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" horizontal={false} />
            <XAxis type="number" tick={{ fill: '#9A9A9A', fontSize: 11 }} unit="%" />
            <YAxis dataKey="name" type="category" width={120} tick={{ fill: '#F5F5F5', fontSize: 12 }} />
            <Tooltip contentStyle={{ background: '#141414', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12 }} formatter={(v) => [`${Number(v).toFixed(2)}%`, t.portfolio.impact]} />
            <ReferenceLine x={0} stroke="#9A9A9A" />
            <Bar dataKey="impact_pct" isAnimationActive={false} radius={4}>
              {scenarios.map((s) => <Cell key={s.name} fill={s.impact_pct < 0 ? '#F87171' : '#34D399'} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <TextTable caption={t.portfolio.stress} head={['Scenario', `${t.portfolio.impact} (%)`, t.portfolio.assumption]} rows={scenarios.map((s) => [s.name, s.impact_pct.toFixed(2), s.assumption])} />
    </div>
  )
}
