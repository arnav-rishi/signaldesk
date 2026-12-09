import { useCallback, useEffect, useRef, useState } from 'react'
import { getSource, type DataSource } from '../api/source'
import type { Envelope } from '../models'
import { useApp } from './app'

export interface Async<T> {
  data: T | null
  loading: boolean
  error: string | null
  reload: () => void
}

/** Runs an envelope-returning fetch, publishes RunMeta + disclaimer to the shell, refetches when `version` bumps. */
export function useAsync<T>(fn: (src: DataSource) => Promise<Envelope<T>>, deps: unknown[]): Async<T> {
  const { reportMeta, reportDisclaimer, version } = useApp()
  const [state, setState] = useState<{ data: T | null; loading: boolean; error: string | null }>({ data: null, loading: true, error: null })
  const [nonce, setNonce] = useState(0)
  const fnRef = useRef(fn)
  fnRef.current = fn

  useEffect(() => {
    let alive = true
    setState((s) => ({ ...s, loading: true, error: null }))
    getSource()
      .then((src) => fnRef.current(src))
      .then((env) => {
        if (!alive) return
        reportMeta(env.meta)
        reportDisclaimer(env.disclaimer, env.disclaimer_hi)
        setState({ data: env.data, loading: false, error: null })
      })
      .catch((e: unknown) => {
        if (alive) setState({ data: null, loading: false, error: e instanceof Error ? e.message : 'Something went wrong.' })
      })
    return () => {
      alive = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version, nonce])

  const reload = useCallback(() => setNonce((n) => n + 1), [])
  return { ...state, reload }
}
