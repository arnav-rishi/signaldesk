import { useCallback, useEffect, useRef, useState } from 'react'
import { getSource, type DataSource } from '../api/source'
import type { Envelope } from '../models'
import { useApp } from './app'
import { progressBegin, progressEnd } from './progress'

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
  const retries = useRef(0)
  const holding = useRef(false)
  const fnRef = useRef(fn)
  fnRef.current = fn

  useEffect(() => {
    let alive = true
    const end = () => { if (holding.current) { holding.current = false; progressEnd() } }
    if (!holding.current) { holding.current = true; progressBegin() }
    let timer: ReturnType<typeof setTimeout> | undefined
    setState((s) => ({ ...s, loading: true, error: null }))
    getSource()
      .then((src) => fnRef.current(src))
      .then((env) => {
        if (!alive) return
        retries.current = 0
        end()
        reportMeta(env.meta)
        reportDisclaimer(env.disclaimer, env.disclaimer_hi)
        setState({ data: env.data, loading: false, error: null })
      })
      .catch((e: unknown) => {
        if (!alive) return
        const msg = e instanceof Error ? e.message : 'Something went wrong.'
        // the server is still warming up (or just woke from sleep): keep the skeleton and retry quietly
        if (/still running|waking up|Cannot reach/i.test(msg) && retries.current < 30) {
          retries.current += 1
          timer = setTimeout(() => setNonce((n) => n + 1), 4000)
          return
        }
        end()
        setState({ data: null, loading: false, error: msg })
      })
    return () => {
      alive = false
      if (timer) clearTimeout(timer)
      end()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version, nonce])

  const reload = useCallback(() => setNonce((n) => n + 1), [])
  return { ...state, reload }
}
