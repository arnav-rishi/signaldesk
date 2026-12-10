// Tiny hand-off so the help bot can navigate to a page and have that page act once it has loaded.
const KEY = 'sd-pending'
export const setPending = (v: string) => { try { sessionStorage.setItem(KEY, v) } catch { /* private mode */ } }
export function takePending(prefix: string): string | null {
  try {
    const v = sessionStorage.getItem(KEY)
    if (v && v.startsWith(prefix)) { sessionStorage.removeItem(KEY); return v.slice(prefix.length) }
  } catch { /* private mode */ }
  return null
}
