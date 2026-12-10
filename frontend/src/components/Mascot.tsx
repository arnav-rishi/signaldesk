import clsx from 'clsx'

export type Mood = 'hello' | 'think' | 'happy'

/** Sigi, the SignalDesk mascot: a little signal-catcher with a wave antenna. Decorative (aria-hidden). */
export function Mascot({ size = 48, mood = 'hello', className }: { size?: number; mood?: Mood; className?: string }) {
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} aria-hidden="true" focusable="false" className={clsx('sigi', className)}>
      <path d="M32 14 V8" style={{ stroke: "rgb(var(--up))" }} strokeWidth="2.5" strokeLinecap="round" />
      <path className="sigi-wave" d="M22 6 q3 -5 6 0 t6 0 t6 0" fill="none" style={{ stroke: "rgb(var(--up))" }} strokeWidth="2.2" strokeLinecap="round" />
      <rect x="10" y="14" width="44" height="38" rx="16" style={{ fill: "rgb(var(--raised))", stroke: "rgb(var(--ink) / 0.35)" }} strokeWidth="1.5" />
      <rect x="16" y="22" width="32" height="22" rx="10" fill="#050505" />
      <g className="sigi-eyes">
        <circle cx="25" cy="32" r="4.4" fill="#F5F5F5" />
        <circle cx="39" cy="32" r="4.4" fill="#F5F5F5" />
        <circle cx={mood === 'think' ? 26.4 : 25.5} cy={mood === 'think' ? 30.6 : 32.4} r="2" fill="#050505" />
        <circle cx={mood === 'think' ? 40.4 : 39.5} cy={mood === 'think' ? 30.6 : 32.4} r="2" fill="#050505" />
      </g>
      {mood === 'think' ? (
        <path d="M28 40.5 h8" stroke="#9A9A9A" strokeWidth="2" strokeLinecap="round" />
      ) : (
        <path d={mood === 'happy' ? 'M26 39 q6 7 12 0' : 'M27 39.5 q5 4 10 0'} fill="none" style={{ stroke: "rgb(var(--up))" }} strokeWidth="2.2" strokeLinecap="round" />
      )}
      <circle cx="17.5" cy="38" r="2.2" fill="#F87171" opacity="0.35" />
      <circle cx="46.5" cy="38" r="2.2" fill="#F87171" opacity="0.35" />
      {mood === 'hello' && <path className="sigi-hand" d="M54 30 q6 -4 6 -10" fill="none" style={{ stroke: "rgb(var(--ink))" }} strokeWidth="2.6" strokeLinecap="round" />}
    </svg>
  )
}
