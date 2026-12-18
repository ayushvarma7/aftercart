import { useEffect, useState } from 'react'
import type { Summary } from '../api/types'
import { backoffMs } from './resilience'

export interface Tick extends Summary {
  t: number
}

export type StreamStatus = 'connecting' | 'live' | 'reconnecting'

/**
 * Subscribe to the server-sent metrics stream. The browser retries by itself while the
 * connection is merely interrupted; if it gives up (the stream is closed) we reopen it with
 * exponential backoff. `status` lets the page say so instead of showing stale data silently.
 */
export function useMetricsStream(windowS = 600, keep = 90) {
  const [latest, setLatest] = useState<Summary | null>(null)
  const [history, setHistory] = useState<Tick[]>([])
  const [status, setStatus] = useState<StreamStatus>('connecting')
  useEffect(() => {
    if (typeof EventSource === 'undefined') return
    let es: EventSource | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let attempt = 0
    let stopped = false
    const open = () => {
      es = new EventSource(`/v1/metrics/stream?window=${windowS}`)
      es.onopen = () => {
        attempt = 0
        setStatus('live')
      }
      es.onerror = () => {
        setStatus('reconnecting')
        if (es?.readyState === EventSource.CLOSED && !stopped) {
          es.close()
          timer = setTimeout(open, backoffMs(attempt++))
        }
      }
      es.onmessage = (ev) => {
        try {
          const s = JSON.parse(ev.data as string) as Summary
          setLatest(s)
          setStatus('live')
          setHistory((h) => [...h.slice(-(keep - 1)), { ...s, t: Date.now() }])
        } catch {
          /* ignore malformed tick */
        }
      }
    }
    open()
    return () => {
      stopped = true
      clearTimeout(timer)
      es?.close()
    }
  }, [windowS, keep])
  return { latest, history, status, connected: status === 'live' }
}
