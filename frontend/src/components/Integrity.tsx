import clsx from 'clsx'
import { Code2 } from 'lucide-react'
import type { IntegrityFlag } from '../models'
import { useT } from '../i18n'
import { DecisionPill } from './ui'

/** Hidden or injected text is shown as inert, escaped monospace data. It is never rendered as HTML or run. */
export function InertCodeBox({ text, spans }: { text: string; spans?: { start: number; end: number }[] }) {
  const t = useT()
  const parts: { s: string; hit: boolean }[] = []
  let pos = 0
  for (const sp of [...(spans ?? [])].sort((a, b) => a.start - b.start)) {
    if (sp.start > pos) parts.push({ s: text.slice(pos, sp.start), hit: false })
    parts.push({ s: text.slice(sp.start, sp.end), hit: true })
    pos = Math.max(pos, sp.end)
  }
  parts.push({ s: text.slice(pos), hit: false })
  return (
    <figure className="overflow-hidden rounded-xl border border-caution/40 bg-black">
      <figcaption className="flex items-center gap-2 border-b border-caution/30 bg-caution/10 px-3 py-1.5 text-xs font-medium text-caution">
        <Code2 className="h-3.5 w-3.5" aria-hidden="true" />{t.integrity.inert}
      </figcaption>
      <pre tabIndex={0} className="mono max-h-56 overflow-auto whitespace-pre-wrap break-words p-3 text-xs leading-relaxed text-muted" data-testid="inert-code">
        {parts.map((p, i) => (p.hit ? <mark key={i} className="rounded bg-down/25 px-0.5 text-down">{p.s}</mark> : <span key={i}>{p.s}</span>))}
      </pre>
    </figure>
  )
}

export function QuarantineTable({ flags, selected, onSelect }: { flags: IntegrityFlag[]; selected: string | null; onSelect: (docId: string) => void }) {
  const t = useT()
  if (!flags.length) return <p className="text-sm text-muted">{t.integrity.empty}</p>
  const c = t.integrity.cols
  return (
    <div tabIndex={0} role="region" aria-label={t.integrity.table} className="overflow-x-auto rounded-xl border border-line">
      <table className="w-full min-w-[640px] text-left text-sm">
        <caption className="visually-hidden">{t.integrity.table}</caption>
        <thead className="bg-raised text-xs text-muted"><tr>{[c.item, c.source, c.reason, c.by, c.status].map((h) => <th key={h} scope="col" className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
        <tbody>
          {flags.map((f, i) => (
            <tr key={`${f.doc_id}-${f.reason_code}-${i}`} className={clsx('border-t border-line', selected === f.doc_id && 'bg-raised')}>
              <td className="max-w-xs px-3 py-2">
                <button type="button" onClick={() => onSelect(f.doc_id)} aria-pressed={selected === f.doc_id} className="text-left underline decoration-dotted underline-offset-4">
                  <span className="mono text-info">{f.doc_id}</span> <span className="line-clamp-1">{f.title}</span>
                </button>
              </td>
              <td className="px-3 py-2">{f.source}</td>
              <td className="mono px-3 py-2 text-xs">{f.reason_code}</td>
              <td className="px-3 py-2 capitalize">{f.detected_by}</td>
              <td className="px-3 py-2"><DecisionPill decision={f.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

