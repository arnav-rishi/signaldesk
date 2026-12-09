import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { Claim, EvidenceView, SourceDocument } from '../models'
import { Modal, StatusPill, TierBadge } from './ui'
import { CheckCircle2, CircleDashed } from 'lucide-react'

interface EvCtx {
  view: EvidenceView | null
  claims: Map<string, Claim>
  docs: Map<string, SourceDocument>
}
const Ctx = createContext<EvCtx>({ view: null, claims: new Map(), docs: new Map() })
export const useEvidence = () => useContext(Ctx)

/** Loads the evidence ledger once per ticker so any citation chip below can open its exact passage. */
export function EvidenceScope({ children }: { children: ReactNode }) {
  const { ticker } = useApp()
  const { data } = useAsync((s) => s.getEvidence('latest', ticker), [ticker])
  const value = useMemo<EvCtx>(
    () => ({ view: data, claims: new Map((data?.claims ?? []).map((c) => [c.claim_id, c])), docs: new Map((data?.documents ?? []).map((d) => [d.doc_id, d])) }),
    [data],
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function PassageViewer({ claim, doc }: { claim: Claim; doc: SourceDocument | undefined }) {
  const t = useT()
  const { start, end } = claim.citation
  const text = doc?.text ?? ''
  const ctx = 280
  const from = Math.max(0, start - ctx)
  const to = Math.min(text.length, end + ctx)
  return (
    <div className="space-y-4">
      <p className="text-base">{claim.fact}</p>
      <blockquote className="rounded-xl border border-line bg-surface p-4 text-sm leading-relaxed" data-testid="passage">
        {from > 0 && '… '}
        {text.slice(from, start)}
        <mark className="span-hit">{text.slice(start, end)}</mark>
        {text.slice(end, to)}
        {to < text.length && ' …'}
      </blockquote>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        <dt className="text-muted">{t.evidence.document}</dt>
        <dd>
          {doc?.title ?? claim.citation.doc_id}
          {doc?.url && /^https?:\/\//.test(doc.url) && (
            <a href={doc.url} target="_blank" rel="noopener noreferrer" className="ml-2 inline-flex items-center gap-1 text-info underline">
              {doc.publisher}<ExternalLink className="h-3 w-3" aria-hidden="true" /><span className="visually-hidden"> (opens in a new tab)</span>
            </a>
          )}
        </dd>
        <dt className="text-muted">{t.tierLabel}</dt><dd><TierBadge tier={claim.tier} /></dd>
        <dt className="text-muted">{t.evidence.page}</dt><dd className="mono">{claim.citation.page ?? '-'}</dd>
        <dt className="text-muted">{t.evidence.paragraph}</dt><dd className="mono">{claim.citation.paragraph ?? '-'}</dd>
        <dt className="text-muted">doc_id / span</dt><dd className="mono">{claim.citation.doc_id} [{start}:{end}]</dd>
      </dl>
      <div>
        <p className="mb-1 text-xs uppercase tracking-wider text-muted">{t.evidence.checks}</p>
        <ul className="space-y-1 text-sm">
          {claim.verifier.map((v) => <li key={v} className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-up" aria-hidden="true" />{v}</li>)}
        </ul>
        <div className="mt-2">
          <StatusPill tone={claim.eligible ? 'up' : 'muted'} icon={claim.eligible ? CheckCircle2 : CircleDashed}>{claim.eligible ? t.evidence.eligible : t.evidence.notEligible}</StatusPill>
        </div>
      </div>
    </div>
  )
}

/** Citation chip: opens the exact highlighted passage behind a claim. */
export function CitationChip({ claimId }: { claimId: string }) {
  const { claims, docs } = useEvidence()
  const [open, setOpen] = useState(false)
  const claim = claims.get(claimId)
  const label = (
    <span className="mono">{claimId}</span>
  )
  if (!claim) return <span className="mono inline-flex rounded-md border border-line px-1.5 py-0.5 text-[11px] text-muted" title="Claim not in the current ledger">{label}</span>
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} aria-haspopup="dialog"
        className="mono inline-flex items-center gap-1 rounded-md border border-info/40 bg-info/10 px-1.5 py-0.5 text-[11px] text-info hover:bg-info/20">
        {label}<span aria-hidden="true">T{claim.tier}</span><span className="visually-hidden">, tier {claim.tier}, open source passage</span>
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title={`${claimId}`}>
        <PassageViewer claim={claim} doc={docs.get(claim.citation.doc_id)} />
      </Modal>
    </>
  )
}

export const Chips = ({ ids }: { ids: string[] }) => (
  <span className="inline-flex flex-wrap gap-1 align-middle">{ids.map((id) => <CitationChip key={id} claimId={id} />)}</span>
)
