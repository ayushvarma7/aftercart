import { useEffect, useState } from 'react'
import type { Summary } from '../api/types'

export interface Tick extends Summary {
  t: number
}

/** Subscribe to the server-sent metrics stream; falls back to nothing if SSE is unavailable. */
export function useMetricsStream(windowS = 600, keep = 90) {
  const [latest, setLatest] = useState<Summary | null>(null)
  const [history, setHistory] = useState<Tick[]>([])
  const [connected, setConnected] = useState(false)
  useEffect(() => {
    if (typeof EventSource === 'undefined') return
    const es = new EventSource(`/v1/metrics/stream?window=${windowS}`)
    es.onopen = () => setConnected(true)
    es.onerror = () => setConnected(false)
    es.onmessage = (ev) => {
      try {
        const s = JSON.parse(ev.data as string) as Summary
        setLatest(s)
        setHistory((h) => [...h.slice(-(keep - 1)), { ...s, t: Date.now() }])
      } catch {
        /* ignore malformed tick */
      }
    }
    return () => es.close()
  }, [windowS, keep])
  return { latest, history, connected }
}
