import { Play, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { getSource } from '../api/source'
import { EvidenceScope } from '../components/Evidence'
import { PipelineStepper, RunDiffCard, RunHistory, RunProgress, type StepState } from '../components/Pipeline'
import { Card, ErrorState, Note, SectionLabel } from '../components/ui'
import { takePending } from '../help/pending'
import { useApp } from '../hooks/app'
import { useAsync } from '../hooks/useAsync'
import { useT } from '../i18n'
import type { FeedForm, PresetOut, RunDiff } from '../models'

const EMPTY: FeedForm = { type: 'news', source_name: '', source_url: '', published_at: '', text: '', ticker: '', file: null }

export default function JudgeConsole() {
  const t = useT()
  const { ticker, bump, meta } = useApp()
  const { data: presets } = useAsync((s) => s.getPresets(), [])
  const { data: runs, reload: reloadRuns } = useAsync((s) => s.getRuns(), [])
  const [form, setForm] = useState<FeedForm>(EMPTY)
  const [steps, setSteps] = useState<StepState>({})
  const [diff, setDiff] = useState<RunDiff | null>(null)
  const [running, setRunning] = useState(false)
  const [phase, setPhase] = useState<'uploading' | 'running' | 'done'>('uploading')
  const [elapsed, setElapsed] = useState(0)
  const progressRef = useRef<HTMLDivElement>(null)
  const resultRef = useRef<HTMLDivElement>(null)
  const [error, setError] = useState<string | null>(null)
  const abort = useRef<AbortController | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  useEffect(() => () => abort.current?.abort(), [])

  const run = useCallback(async (f: FeedForm) => {
    setRunning(true); setError(null); setSteps({}); setDiff(null); setPhase('uploading'); setElapsed(0)
    const t0 = Date.now()
    const tick = setInterval(() => setElapsed(Math.round((Date.now() - t0) / 1000)), 500)
    requestAnimationFrame(() => progressRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' }))
    abort.current?.abort()
    abort.current = new AbortController()
    try {
      const src = await getSource()
      const item = (await src.addFeedItem({ ...f, ticker: f.ticker || '' })).data
      setPhase('running')
      await src.rerun(ticker, item.item_id, (e) => {
        if (e.event === 'step') setSteps((s) => ({ ...s, [e.step]: e }))
        else if (e.event === 'diff') setDiff(e.payload)
        else setError(e.detail)
      }, abort.current.signal)
      setPhase('done'); bump(); reloadRuns()
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' }))
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setError(e instanceof Error ? e.message : 'Error')
    } finally { clearInterval(tick); setRunning(false) }
  }, [ticker, bump, reloadRuns])

  const applyPreset = async (p: PresetOut) => {
    const src = await getSource()
    const next: FeedForm = p.item
      ? { type: p.item.type ?? 'news', source_name: p.item.source_name ?? '', source_url: p.item.source_url ?? '', published_at: '', text: p.item.text ?? '', ticker: '', file: null }
      : { ...EMPTY, type: 'document', source_name: 'upload', file: p.file_url ? await src.fetchPresetFile(p.file_url) : null }
    setForm(next)
    void run(next)
  }

  useEffect(() => {
    if (!presets) return
    const start = (key: string) => { const p = presets.find((x) => x.key === key); if (p) void applyPreset(p) }
    const pending = takePending('preset:')
    if (pending) start(pending)
    const on = (e: Event) => start((e as CustomEvent<string>).detail)
    window.addEventListener('sd:preset', on)
    return () => window.removeEventListener('sd:preset', on)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [presets])

  const set = <K extends keyof FeedForm>(k: K, v: FeedForm[K]) => setForm((f) => ({ ...f, [k]: v }))
  const input = 'mt-1 w-full rounded-xl border border-line bg-raised px-3 py-2 text-sm'
  const canSubmit = !running && (form.text.trim().length > 0 || form.file !== null)

  return (
    <EvidenceScope>
      <h1 className="mb-1 font-heading text-3xl font-semibold">{t.judge.title} <span className="mono text-muted">{ticker}</span></h1>
      {meta && !meta.llm_available && <div className="my-3"><Note tone="caution">The debate and explainer need an LLM key on the server. The gate, verifier, forecast engine and risk manager still run.</Note></div>}
      <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-6">
          <Card>
            <SectionLabel n="01">{t.judge.presets}</SectionLabel>
            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
              {(presets ?? []).map((p) => (
                <button key={p.key} type="button" disabled={running} onClick={() => void applyPreset(p)}
                  className="rounded-xl border border-line bg-surface p-4 text-left hover:border-ink/40 disabled:opacity-50">
                  <span className="flex items-center gap-2 font-medium"><Play className="h-4 w-4" aria-hidden="true" />{p.label}</span>
                  <span className="mt-1 block text-xs text-muted">{p.description}</span>
                </button>
              ))}
            </div>
            <form className="mt-6 space-y-4" onSubmit={(e) => { e.preventDefault(); void run(form) }} aria-label={t.judge.form}>
              <h2 className="text-lg font-semibold">{t.judge.form}</h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <label className="text-sm text-muted">{t.judge.type}
                  <select className={input} value={form.type} onChange={(e) => set('type', e.target.value as FeedForm['type'])}>
                    {(['news', 'filing', 'social', 'document'] as const).map((k) => <option key={k} value={k}>{t.judge.types[k]}</option>)}
                  </select>
                </label>
                <label className="text-sm text-muted">{t.judge.sourceName}<input className={input} value={form.source_name} onChange={(e) => set('source_name', e.target.value)} maxLength={120} /></label>
                <label className="text-sm text-muted">{t.judge.sourceUrl}<input className={input + ' mono'} type="url" inputMode="url" value={form.source_url} onChange={(e) => set('source_url', e.target.value)} placeholder="https://" /></label>
                <label className="text-sm text-muted">{t.judge.published}<input className={input} type="datetime-local" value={form.published_at} onChange={(e) => set('published_at', e.target.value)} /></label>
              </div>
              <label className="block text-sm text-muted">{t.judge.text}<textarea className={input + ' min-h-32'} value={form.text} onChange={(e) => set('text', e.target.value)} maxLength={20000} /></label>
              <div className="flex flex-wrap items-center gap-3">
                <input ref={fileInput} id="feed-file" type="file" accept=".pdf,.txt,.md,.html,.htm" className="visually-hidden" onChange={(e) => set('file', e.target.files?.[0] ?? null)} />
                <label htmlFor="feed-file" className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-line bg-raised px-4 py-2 text-sm focus-within:outline focus-within:outline-2 focus-within:outline-info hover:border-ink/40">
                  <Upload className="h-4 w-4" aria-hidden="true" />{form.file ? form.file.name : t.judge.file}
                </label>
                <button type="submit" disabled={!canSubmit} className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-bg disabled:opacity-40">{running ? t.judge.running : t.judge.submit}</button>
              </div>
              <p className="text-xs text-muted">{t.judge.typeNote}</p>
            </form>
          </Card>
          {(running || Object.keys(steps).length > 0) && (
            <div ref={progressRef} className="scroll-mt-24">
              <Card>
                <SectionLabel n="02">{t.judge.stepper}</SectionLabel>
                <div className="mt-4 space-y-4"><RunProgress steps={steps} phase={phase} elapsed={elapsed} /><PipelineStepper steps={steps} running={running} /></div>
              </Card>
            </div>
          )}
          {error && <ErrorState message={error} />}
          <div ref={resultRef} className="scroll-mt-24">{diff && <RunDiffCard diff={diff} />}</div>
        </div>
        <aside aria-label={t.judge.history}>
          <Card><SectionLabel n="04">{t.judge.history}</SectionLabel><div className="mt-4"><RunHistory runs={runs ?? []} /></div></Card>
        </aside>
      </div>
    </EvidenceScope>
  )
}
