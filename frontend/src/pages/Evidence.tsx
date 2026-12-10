import { useMemo, useState } from 'react'
import { CircleDashed, ShieldCheck, TriangleAlert } from 'lucide-react'
import clsx from 'clsx'
import { PassageViewer } from '../components/Evidence'
import { Card, ErrorState, Loading, Note, SectionLabel, StatusPill, TierBadge } from '../components/ui'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { EvidenceView } from '../models'

function Body({ v }: { v: EvidenceView }) {
  const t = useT()
  const [docId, setDocId] = useState<string | null>(null)
  const [claimId, setClaimId] = useState<string | null>(null)
  const [status, setStatus] = useState('all')
  const [tier, setTier] = useState('all')
  const docs = new Map(v.documents.map((d) => [d.doc_id, d]))
  const claims = useMemo(
    () => v.claims.filter((c) => (!docId || c.citation.doc_id === docId) && (status === 'all' || c.status === status) && (tier === 'all' || String(c.tier) === tier)),
    [v.claims, docId, status, tier],
  )
  const selected = v.claims.find((c) => c.claim_id === claimId) ?? claims[0]
  const sel = 'rounded-full border border-line bg-raised px-3 py-1.5 text-sm'
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <Card>
          <SectionLabel n="01">{t.evidence.library}</SectionLabel>
          <ul className="mt-4 max-h-[34rem] space-y-1.5 overflow-y-auto pr-1">
            <li>
              <button type="button" aria-pressed={docId === null} onClick={() => setDocId(null)} className={clsx('w-full rounded-xl border px-3 py-2 text-left text-sm', docId === null ? 'border-ink/40 bg-raised' : 'border-line hover:border-ink/30')}>{t.evidence.all} ({v.documents.length})</button>
            </li>
            {v.documents.map((d) => (
              <li key={d.doc_id}>
                <button type="button" aria-pressed={docId === d.doc_id} onClick={() => setDocId(d.doc_id)}
                  className={clsx('flex w-full items-start gap-2 rounded-xl border px-3 py-2 text-left text-sm', docId === d.doc_id ? 'border-ink/40 bg-raised' : 'border-line hover:border-ink/30')}>
                  <TierBadge tier={d.tier} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">{d.title}</span>
                    <span className="mono block text-[11px] text-muted">{d.doc_id} · {d.publisher}{d.is_fallback ? ' · snapshot' : ''}</span>
                  </span>
                  {d.gate_decision !== 'accepted' && <StatusPill tone={d.gate_decision === 'sanitised' ? 'caution' : 'info'} icon={TriangleAlert}>{t.status[d.gate_decision as 'sanitised' | 'pending']}</StatusPill>}
                </button>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <SectionLabel n="02">{t.evidence.viewer}</SectionLabel>
          <div className="mt-4">{selected ? <PassageViewer claim={selected} doc={docs.get(selected.citation.doc_id)} /> : <p className="text-sm text-muted">{t.evidence.selectClaim}</p>}</div>
        </Card>
      </div>

      <Card>
        <SectionLabel n="03">{t.evidence.table}</SectionLabel>
        <div className="mt-4 flex flex-wrap gap-3">
          <label className="flex items-center gap-2 text-sm text-muted">{t.evidence.filterStatus}
            <select value={status} onChange={(e) => setStatus(e.target.value)} className={sel}>
              <option value="all">{t.evidence.all}</option><option value="supported">{t.status.supported}</option><option value="partial">{t.status.partial}</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm text-muted">{t.evidence.filterTier}
            <select value={tier} onChange={(e) => setTier(e.target.value)} className={sel}>
              <option value="all">{t.evidence.all}</option>{[1, 2, 3, 4].map((n) => <option key={n} value={n}>{t.tierLabel} {n}</option>)}
            </select>
          </label>
        </div>
        <div tabIndex={0} role="region" aria-label={t.evidence.table} className="mt-3 max-h-96 overflow-auto rounded-xl border border-line">
          <table className="w-full text-left text-sm">
            <caption className="visually-hidden">{t.evidence.table}</caption>
            <thead className="sticky top-0 bg-raised text-xs text-muted"><tr><th scope="col" className="px-3 py-2">ID</th><th scope="col" className="px-3 py-2">Claim</th><th scope="col" className="px-3 py-2">{t.tierLabel}</th><th scope="col" className="px-3 py-2">{t.evidence.filterStatus}</th></tr></thead>
            <tbody>
              {claims.map((c) => (
                <tr key={c.claim_id} className={clsx('cursor-pointer border-t border-line hover:bg-raised/60', selected?.claim_id === c.claim_id && 'bg-raised')}>
                  <td className="px-3 py-2"><button type="button" className="mono text-info underline" onClick={() => setClaimId(c.claim_id)}>{c.claim_id}</button></td>
                  <td className="px-3 py-2">{c.fact}</td>
                  <td className="px-3 py-2"><TierBadge tier={c.tier} /></td>
                  <td className="px-3 py-2"><StatusPill tone={c.status === 'supported' ? 'up' : 'caution'} icon={c.status === 'supported' ? ShieldCheck : CircleDashed}>{t.status[c.status]}</StatusPill></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-muted"><span className="mono">{v.dropped}</span> / <span className="mono">{v.drafted}</span> drafted claims were dropped by the verifier.</p>
      </Card>

      <Card>
        <SectionLabel n="04">{t.evidence.sources}</SectionLabel>
        <ul className="mt-3 flex flex-wrap gap-2">{v.sources.map((s) => <li key={s} className="rounded-full border border-line bg-raised px-3 py-1 text-xs">{s}</li>)}</ul>
      </Card>
    </div>
  )
}

export default function EvidencePage() {
  const { ticker } = useApp()
  const t = useT()
  const { lang } = useApp()
  const { data, loading, error, reload } = useAsync((s) => s.getEvidence('latest', ticker), [ticker])
  return (
    <>
      <h1 className="mb-5 font-heading text-3xl font-semibold">{t.nav.evidence} <span className="mono text-muted">{ticker}</span></h1>
      {lang === 'hi' && <div className="mb-4"><Note>{t.englishOnly}</Note></div>}
      {loading && !data ? <Loading rows={3} /> : error || !data ? <ErrorState message={error ?? ''} onRetry={reload} /> : <Body v={data} />}
    </>
  )
}
