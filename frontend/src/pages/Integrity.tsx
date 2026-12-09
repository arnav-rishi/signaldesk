import { useState } from 'react'
import { InertCodeBox, QuarantineTable } from '../components/Integrity'
import { Card, ErrorState, Loading, SectionLabel, TierBadge } from '../components/ui'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { IntegrityReport } from '../models'

function Body({ r }: { r: IntegrityReport }) {
  const t = useT()
  const [sel, setSel] = useState<string | null>(null)
  const flags = r.flags.filter((f) => f.status === 'quarantined' || f.status === 'sanitised')
  const doc = r.sanitised_docs.find((d) => d.doc_id === sel)
  const selFlags = flags.filter((f) => f.doc_id === sel)
  const stats: [string, number][] = [[t.integrity.stats.ingested, r.ingested], [t.integrity.stats.accepted, r.accepted], [t.integrity.stats.quarantined, r.quarantined], [t.integrity.stats.injections, r.injections_blocked]]
  return (
    <div className="space-y-6">
      <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {stats.map(([k, v]) => <div key={k} className="card p-4"><dt className="text-xs uppercase tracking-wider text-muted">{k}</dt><dd className="mono mt-1 font-heading text-3xl font-semibold">{v}</dd></div>)}
      </dl>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Card><SectionLabel n="01">{t.integrity.table}</SectionLabel><div className="mt-4"><QuarantineTable flags={flags} selected={sel} onSelect={setSel} /></div></Card>
        <Card>
          <SectionLabel n="02">{t.integrity.detail}</SectionLabel>
          <div className="mt-4 space-y-3">
            {!sel && <p className="text-sm text-muted">{t.integrity.select}</p>}
            {selFlags.map((f, i) => (
              <div key={i} className="space-y-2">
                <p className="mono text-xs text-muted">{f.reason_code} · {f.detected_by}</p>
                <p className="text-sm">{f.log_line}</p>
                {f.snippet && <InertCodeBox text={f.snippet} />}
              </div>
            ))}
            {doc && <InertCodeBox text={doc.text} spans={doc.hidden_spans} />}
          </div>
        </Card>
      </div>
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <Card>
          <SectionLabel n="03">{t.integrity.tiers}</SectionLabel>
          <ul className="mt-4 space-y-2 text-sm">{([1, 2, 3, 4] as const).map((n) => <li key={n} className="flex items-center gap-3"><TierBadge tier={n} />{t.integrity.tier[n]}</li>)}</ul>
        </Card>
        <Card><SectionLabel n="04">{t.integrity.rule}</SectionLabel><p className="mt-4 text-sm leading-relaxed">{t.integrity.ruleText}</p></Card>
      </div>
    </div>
  )
}

export default function IntegrityPage() {
  const { ticker } = useApp()
  const t = useT()
  const { data, loading, error, reload } = useAsync((s) => s.getIntegrity('latest', ticker), [ticker])
  return (
    <>
      <h1 className="mb-5 font-heading text-3xl font-semibold">{t.nav.integrity} <span className="mono text-muted">{ticker}</span></h1>
      {loading && !data ? <Loading rows={3} /> : error || !data ? <ErrorState message={error ?? ''} onRetry={reload} /> : <Body r={data} />}
    </>
  )
}
