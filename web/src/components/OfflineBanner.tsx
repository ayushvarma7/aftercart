import { useEffect, useState } from 'react'

/** A fixed-height strip so showing it never shifts the page layout. */
export function OfflineBanner() {
  const [online, setOnline] = useState(() => navigator.onLine)
  useEffect(() => {
    const up = () => setOnline(true)
    const down = () => setOnline(false)
    window.addEventListener('online', up)
    window.addEventListener('offline', down)
    return () => {
      window.removeEventListener('online', up)
      window.removeEventListener('offline', down)
    }
  }, [])
  return (
    <div
      aria-live="polite"
      data-testid="offline-banner"
      className={`overflow-hidden bg-amber-100 text-center text-sm text-amber-950 transition-[height] ${online ? 'h-0' : 'h-8 leading-8'}`}
    >
      {online ? '' : 'You are offline. Checkout still works; offers are paused.'}
    </div>
  )
}
