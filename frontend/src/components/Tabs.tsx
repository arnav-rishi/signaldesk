import { useId, useRef, type KeyboardEvent, type ReactNode } from 'react'
import clsx from 'clsx'

export interface TabDef<K extends string> { key: K; label: string }

/** WAI-ARIA tabs: arrow keys move focus, Home/End jump, panel is labelled by its tab. */
export function Tabs<K extends string>({ tabs, value, onChange, label, children }: { tabs: TabDef<K>[]; value: K; onChange: (k: K) => void; label: string; children: ReactNode }) {
  const id = useId()
  const refs = useRef<(HTMLButtonElement | null)[]>([])
  const onKey = (e: KeyboardEvent, i: number) => {
    const n = tabs.length
    const next = e.key === 'ArrowRight' ? (i + 1) % n : e.key === 'ArrowLeft' ? (i - 1 + n) % n : e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : -1
    if (next < 0) return
    e.preventDefault()
    const t = tabs[next]
    if (t) { onChange(t.key); refs.current[next]?.focus() }
  }
  return (
    <div>
      <div role="tablist" aria-label={label} className="inline-flex rounded-full border border-line bg-raised p-0.5">
        {tabs.map((t, i) => (
          <button key={t.key} ref={(el) => { refs.current[i] = el }} role="tab" id={`${id}-${t.key}`} aria-selected={value === t.key} aria-controls={`${id}-panel`}
            tabIndex={value === t.key ? 0 : -1} onClick={() => onChange(t.key)} onKeyDown={(e) => onKey(e, i)}
            className={clsx('rounded-full px-4 py-1.5 text-sm font-medium', value === t.key ? 'bg-ink text-bg' : 'text-muted hover:text-ink')}>
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${value}`} tabIndex={0} className="mt-4 outline-none">{children}</div>
    </div>
  )
}
