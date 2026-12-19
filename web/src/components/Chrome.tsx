import type { ReactNode } from 'react'

/**
 * One header for the whole product. The platform header and the storefront bar both render
 * this, so height, padding, border, wordmark weight and action styling are identical.
 * Only the brand mark (and the store accent through CSS variables) differ.
 */
export function Chrome({
  brand,
  nav,
  actions,
  strip,
  tone = 'platform',
}: {
  brand: ReactNode
  nav?: ReactNode
  actions?: ReactNode
  strip?: ReactNode
  tone?: 'platform' | 'store'
}) {
  return (
    <header
      data-chrome={tone}
      className={`${tone === 'store' ? 'sticky top-0' : 'relative'} z-30 border-b border-line bg-white/95 text-ink backdrop-blur`}
      style={
        tone === 'store'
          ? {
              background: 'color-mix(in srgb, var(--surface) 94%, transparent)',
              borderColor: 'color-mix(in srgb, var(--ink) 12%, transparent)',
              color: 'var(--ink)',
            }
          : undefined
      }
    >
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-6">
          {brand}
          {nav}
        </div>
        <div className="flex shrink-0 items-center gap-3">{actions}</div>
      </div>
      {strip}
    </header>
  )
}

/** The wordmark text style shared by platform and stores. */
export const wordmarkCls = 'font-display text-[1.125rem] font-extrabold tracking-[-0.02em]'

/** Nav link style shared by platform and stores. */
export const navLinkCls = (active: boolean) =>
  `inline-flex h-9 items-center rounded-lg px-3 text-sm font-medium transition ${
    active ? 'bg-sunken text-ink' : 'text-muted hover:bg-sunken hover:text-ink'
  }`
