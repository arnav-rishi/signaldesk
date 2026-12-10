// The ONLY gateway to data. liveSource calls the FastAPI backend (default in every build).
// mockSource (src/data/mock.ts) is loaded only when VITE_DATA_SOURCE=mock, for parallel dev work.
import type {
  Calibration, Company, Debate, Envelope, EvidenceView, FeedForm, FeedItem, Forecast, Glossary, IntegrityReport, Portfolio,
  PresetOut, PriceSeries, RerunEvent, RunSummary, TradeCheck, TradeTicket,
} from '../models'

export interface DataSource {
  getCompanies(): Promise<Envelope<Company[]>>
  getForecast(ticker: string): Promise<Envelope<Forecast>>
  getPrices(ticker: string): Promise<Envelope<PriceSeries>>
  getDebate(run: string, ticker: string): Promise<Envelope<Debate>>
  getEvidence(run: string, ticker: string): Promise<Envelope<EvidenceView>>
  getIntegrity(run: string, ticker?: string): Promise<Envelope<IntegrityReport>>
  getPortfolio(): Promise<Envelope<Portfolio>>
  checkTrade(ticket: TradeTicket): Promise<Envelope<TradeCheck>>
  getCalibration(): Promise<Envelope<Calibration>>
  getRuns(): Promise<Envelope<RunSummary[]>>
  getPresets(): Promise<Envelope<PresetOut[]>>
  getGlossary(): Promise<Envelope<Glossary>>
  speechUrl(ticker: string, lang: 'en' | 'hi'): string
  fetchPresetFile(url: string): Promise<File>
  addFeedItem(form: FeedForm): Promise<Envelope<FeedItem>>
  rerun(ticker: string, itemId: string | null, onEvent: (e: RerunEvent) => void, signal?: AbortSignal): Promise<void>
}

const BASE: string = import.meta.env.VITE_API_URL ?? ''

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, init)
  } catch {
    throw new ApiError(0, 'Cannot reach the SignalDesk server. It may be waking up; please try again in a few seconds.')
  }
  if (!res.ok) {
    let detail = 'Something went wrong. Please try again.'
    try {
      const j = (await res.json()) as { detail?: unknown }
      if (typeof j.detail === 'string') detail = j.detail
    } catch {
      /* keep generic message */
    }
    throw new ApiError(res.status, detail)
  }
  return (await res.json()) as T
}

const get = <T>(p: string) => request<Envelope<T>>(p)

/** Reads a POST server-sent-event stream (EventSource only supports GET). */
async function postSSE(path: string, body: unknown, onEvent: (e: RerunEvent) => void, signal?: AbortSignal): Promise<void> {
  const res = await fetch(BASE + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok || !res.body) throw new ApiError(res.status, 'The analysis could not start.')
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let idx: number
    while ((idx = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, idx)
      buf = buf.slice(idx + 2)
      const line = chunk.split('\n').find((l) => l.startsWith('data: '))
      if (line) onEvent(JSON.parse(line.slice(6)) as RerunEvent)
    }
  }
}

export const liveSource: DataSource = {
  getCompanies: () => get<Company[]>('/companies'),
  getForecast: (t) => get<Forecast>(`/companies/${t}/forecast`),
  getPrices: (t) => get<PriceSeries>(`/companies/${t}/prices?days=30`),
  getDebate: (run, t) => get<Debate>(`/debate/${run}?ticker=${t}`),
  getEvidence: (run, t) => get<EvidenceView>(`/evidence/${run}?ticker=${t}`),
  getIntegrity: (run, t) => get<IntegrityReport>(`/integrity/${run}${t ? `?ticker=${t}` : ''}`),
  getPortfolio: () => get<Portfolio>('/portfolio'),
  checkTrade: (ticket) =>
    request<Envelope<TradeCheck>>('/portfolio/check', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(ticket) }),
  getCalibration: () => get<Calibration>('/calibration'),
  getRuns: () => get<RunSummary[]>('/runs'),
  getPresets: () => get<PresetOut[]>('/presets'),
  getGlossary: () => get<Glossary>('/glossary'),
  speechUrl: (t, lang) => `${BASE}/companies/${t}/speech?lang=${lang}`,
  async fetchPresetFile(url) {
    const res = await fetch(BASE + url)
    if (!res.ok) throw new ApiError(res.status, 'Could not load the preset file.')
    return new File([await res.blob()], 'poisoned_broker_note.pdf', { type: 'application/pdf' })
  },
  addFeedItem(f) {
    const fd = new FormData()
    fd.set('type', f.type)
    fd.set('source_name', f.source_name)
    fd.set('source_url', f.source_url)
    fd.set('published_at', f.published_at)
    fd.set('text', f.text)
    fd.set('ticker', f.ticker)
    if (f.file) fd.set('file', f.file)
    return request<Envelope<FeedItem>>('/feed/items', { method: 'POST', body: fd })
  },
  rerun: (ticker, itemId, onEvent, signal) => postSSE('/analysis/rerun', { ticker, item_id: itemId }, onEvent, signal),
}

async function pick(): Promise<DataSource> {
  if (import.meta.env.VITE_DATA_SOURCE === 'mock') {
    const m = await import('./mockSource')
    return m.mockSource
  }
  return liveSource
}

let cached: Promise<DataSource> | null = null
export const getSource = (): Promise<DataSource> => (cached ??= pick())
