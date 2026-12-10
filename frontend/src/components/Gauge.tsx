import { useT } from '../i18n'
import { pct } from './ui'

/** Semicircle gauge: needle at the probability, band = 80% interval. 50% is the NIFTY-parity tick. */
export function ProbabilityGauge({ p, low, high }: { p: number; low: number; high: number }) {
  const t = useT()
  const R = 90
  const cx = 110
  const cy = 105
  const pt = (v: number, r = R) => {
    const a = Math.PI * (1 - v)
    return [cx + r * Math.cos(a), cy - r * Math.sin(a)] as const
  }
  const arc = (a: number, b: number, r = R) => {
    const [x1, y1] = pt(a, r)
    const [x2, y2] = pt(b, r)
    return `M ${x1} ${y1} A ${r} ${r} 0 0 1 ${x2} ${y2}`
  }
  const [nx, ny] = pt(p, R - 14)
  const [mx, my] = pt(0.5, R + 8)
  const [mx2, my2] = pt(0.5, R - 10)
  return (
    <figure className="glow mx-auto w-full max-w-xs">
      <svg viewBox="0 0 220 125" role="img" aria-label={`${pct(p)} ${t.desk.interval}: ${pct(low)} - ${pct(high)}`} className="w-full">
        <path d={arc(0, 1)} style={{ stroke: "var(--track)" }} strokeWidth="14" fill="none" strokeLinecap="round" />
        <path d={arc(low, high)} style={{ stroke: "rgb(var(--info) / 0.55)" }} strokeWidth="14" fill="none" strokeLinecap="butt" />
        <line x1={mx} y1={my} x2={mx2} y2={my2} style={{ stroke: "rgb(var(--muted))" }} strokeWidth="1.5" />
        <line x1={cx} y1={cy} x2={nx} y2={ny} style={{ stroke: "rgb(var(--ink))" }} strokeWidth="3" strokeLinecap="round" />
        <circle cx={cx} cy={cy} r="5" style={{ fill: "rgb(var(--ink))" }} />
      </svg>
      <figcaption className="-mt-6 text-center">
        <span className="font-heading text-5xl font-semibold tracking-tight mono">{pct(p)}</span>
      </figcaption>
    </figure>
  )
}

/** Horizontal prior -> posterior track with the 80% interval band. */
export function IntervalBand({ prior, posterior, low, high }: { prior: number; posterior: number; low: number; high: number }) {
  const t = useT()
  const left = (v: number) => `${Math.min(Math.max(v, 0), 1) * 100}%`
  return (
    <div>
      <div className="relative h-3 rounded-full bg-raised" role="img" aria-label={`${t.desk.interval} ${pct(low)} - ${pct(high)}; ${t.desk.prior} ${pct(prior)}; ${t.desk.posterior} ${pct(posterior)}`}>
        <div className="absolute inset-y-0 rounded-full bg-info/40" style={{ left: left(low), width: `${(Math.min(high, 1) - Math.max(low, 0)) * 100}%` }} />
        <div className="absolute -top-1 h-5 w-0.5 bg-muted" style={{ left: left(prior) }} />
        <div className="absolute -top-1.5 h-6 w-1 rounded bg-ink" style={{ left: left(posterior) }} />
      </div>
      <div className="mono mt-2 flex justify-between text-xs text-muted">
        <span>0%</span><span>{t.desk.prior} {pct(prior)}</span><span>{t.desk.posterior} {pct(posterior)}</span><span>100%</span>
      </div>
    </div>
  )
}
