import { useSyncExternalStore } from 'react'

// A tiny global counter of in-flight data requests. The thin top bar and the loading screens read it, so the
// progress shown always reflects real work, never a made-up timer.
let inflight = 0
const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())
export const progressBegin = () => { inflight += 1; emit() }
export const progressEnd = () => { inflight = Math.max(0, inflight - 1); emit() }
export const useInflight = (): number =>
  useSyncExternalStore((cb) => { listeners.add(cb); return () => { listeners.delete(cb) } }, () => inflight, () => 0)
