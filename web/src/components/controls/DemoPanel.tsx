import { useState } from 'react'
import { ControlsBar } from './ControlsBar'

/** Demo controls tucked away on storefront pages so the shop itself looks like a shop. */
export function DemoPanel() {
  const [open, setOpen] = useState(false)
  return (
    <div className="fixed bottom-4 left-4 z-40 max-w-[calc(100vw-2rem)]">
      {open && (
        <div
          id="demo-panel"
          role="region"
          aria-label="Session controls"
          className="mb-2 w-[min(92vw,640px)] overflow-hidden rounded-2xl bg-night text-white shadow-2xl ring-1 ring-white/10"
        >
          <div className="px-4 pt-3 text-xs uppercase tracking-widest text-white/80">
            Session controls: change who is shopping, when and on what
          </div>
          <ControlsBar />
        </div>
      )}
      <button
        type="button"
        data-testid="demo-toggle"
        aria-expanded={open}
        aria-controls="demo-panel"
        onClick={() => setOpen((o) => !o)}
        className="inline-flex items-center gap-2 rounded-full bg-night px-4 py-2.5 text-sm font-semibold text-white shadow-xl ring-1 ring-white/15 hover:bg-slate-800"
      >
        <span aria-hidden="true" className="h-2 w-2 rounded-full bg-amber-300" />
        {open ? 'Hide session controls' : 'Session controls'}
      </button>
    </div>
  )
}
