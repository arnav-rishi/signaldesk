import { Globe2, ShieldQuestion, TrendingDown, TrendingUp, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Chips, EvidenceScope } from '../components/Evidence'
import { Tabs } from '../components/Tabs'
import { Card, ErrorState, Loading, Note, SectionLabel, StatusPill, type Tone, pct } from '../components/ui'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { AgentArgument, Debate } from '../models'

type AgentKey = 'bull' | 'bear' | 'risk' | 'macro'
const AGENTS: { key: AgentKey; icon: LucideIcon }[] = [
  { key: 'bull', icon: TrendingUp }, { key: 'bear', icon: TrendingDown }, { key: 'risk', icon: ShieldQuestion }, { key: 'macro', icon: Globe2 },
]
const STANCE_TONE: Record<string, Tone> = { positive: 'up', negative: 'down', cautious: 'caution', neutral: 'muted' }

function Disagreement({ v }: { v: number }) {
  const t = useT()
  return (
    <div>
      <div className="mb-1 flex justify-between text-sm"><span>{t.debate.disagreement}</span><span className="mono">{pct(v)}</span></div>
      <div className="h-2 rounded-full bg-raised" role="meter" aria-label={t.debate.disagreement} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(v * 100)}>
        <div className="h-2 rounded-full bg-caution" style={{ width: `${v * 100}%` }} />
      </div>
    </div>
  )
}

function Judge({ d }: { d: Debate }) {
  const t = useT()
  const v = d.verdict
  if (!v) return null
  const argText = new Map(d.arguments.map((a) => [a.arg_id, a.text]))
  const list = (title: string, items: { arg_id: string; reason: string }[], tone: Tone) => (
    <div>
      <h3 className="mb-2 text-sm font-semibold"><StatusPill tone={tone} icon={tone === 'up' ? TrendingUp : TrendingDown}>{title}</StatusPill></h3>
      <ul className="space-y-2 text-sm">
        {items.map((x) => (
          <li key={x.arg_id} className="rounded-xl border border-line bg-surface p-3">
            <p className="text-muted">{argText.get(x.arg_id)}</p><p className="mt-1">{x.reason}</p>
          </li>
        ))}
      </ul>
    </div>
  )
  return (
    <Card className="border-ink/20" aria-label={t.debate.judge}>
      <SectionLabel n="J">{t.debate.judge}</SectionLabel>
      <p className="mt-3 text-lg leading-relaxed">{v.thesis}</p>
      <div className="mt-4 grid grid-cols-1 gap-6 md:grid-cols-2">{list(t.debate.accepted, v.accepted, 'up')}{list(t.debate.rejected, v.rejected, 'down')}</div>
      <div className="mt-5 grid grid-cols-1 gap-6 md:grid-cols-2">
        <div><p className="text-sm text-muted">{t.debate.final}</p><p className="mono font-heading text-4xl font-semibold">{pct(v.final_p)}</p></div>
        <Disagreement v={v.disagreement} />
      </div>
    </Card>
  )
}

function Columns({ d, round }: { d: Debate; round: 'opening' | 'rebuttal' }) {
  const t = useT()
  const byAgent = (k: AgentKey): AgentArgument[] => d.arguments.filter((a) => a.agent === k && a.round === round)
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
      {AGENTS.map(({ key, icon: Icon }) => {
        const args = byAgent(key)
        const stance = args[0]?.stance ?? 'neutral'
        return (
          <section key={key} aria-label={t.debate.agents[key]} className="card p-4">
            <header className="mb-3 flex items-center justify-between gap-2">
              <h3 className="flex items-center gap-2 font-semibold">
                <span className="grid h-8 w-8 place-items-center rounded-full border border-line bg-raised"><Icon className="h-4 w-4" aria-hidden="true" /></span>
                {t.debate.agents[key]}
              </h3>
              <StatusPill tone={STANCE_TONE[stance] ?? 'muted'} icon={stance === 'negative' ? TrendingDown : stance === 'positive' ? TrendingUp : ShieldQuestion}>{t.debate.stance[stance]}</StatusPill>
            </header>
            <ul className="space-y-3">
              {args.length === 0 && <li className="text-sm text-muted">-</li>}
              {args.map((a) => (
                <li key={a.arg_id} className="rounded-xl border border-line bg-surface p-3 text-sm">
                  <p>{a.text}</p><p className="mt-2"><Chips ids={a.claim_ids} /></p>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

function Body({ d }: { d: Debate }) {
  const t = useT()
  const [round, setRound] = useState<'opening' | 'rebuttal' | 'verdict'>('opening')
  if (!d.verdict && d.arguments.length === 0) return <Note tone="caution">{t.debate.none}</Note>
  return (
    <div className="space-y-5">
      <Tabs label="Debate round" value={round} onChange={setRound} tabs={[
        { key: 'opening', label: t.debate.rounds.opening }, { key: 'rebuttal', label: t.debate.rounds.rebuttal }, { key: 'verdict', label: t.debate.rounds.verdict }]}>
        {round === 'verdict' ? <Judge d={d} /> : <Columns d={d} round={round} />}
      </Tabs>
      {round !== 'verdict' && <Judge d={d} />}
      {d.discarded_arguments > 0 && <p className="text-xs text-muted"><span className="mono">{d.discarded_arguments}</span> {t.debate.discarded}.</p>}
    </div>
  )
}

export default function DebatePage() {
  const { ticker } = useApp()
  const { data, loading, error, reload } = useAsync((s) => s.getDebate('latest', ticker), [ticker])
  const t = useT()
  const { lang } = useApp()
  return (
    <EvidenceScope>
      <h1 className="mb-5 font-heading text-3xl font-semibold">{t.nav.debate} <span className="mono text-muted">{ticker}</span></h1>
      {lang === 'hi' && <div className="mb-4"><Note>{t.englishOnly}</Note></div>}
      {loading && !data ? <Loading rows={2} /> : error || !data ? <ErrorState message={error ?? ''} onRetry={reload} /> : <Body d={data} />}
    </EvidenceScope>
  )
}
