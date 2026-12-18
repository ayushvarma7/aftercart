import type { CSSProperties } from 'react'
import type { Store } from '../api/types'

const FONTS: Record<string, string> = {
  display: '"Avenir Next", "Century Gothic", "Trebuchet MS", system-ui, sans-serif',
  serif: 'Georgia, "Iowan Old Style", "Palatino Linotype", serif',
  sans: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
  mono: 'ui-monospace, "SF Mono", Menlo, Consolas, monospace',
  rounded: 'ui-rounded, "SF Pro Rounded", "Nunito", system-ui, sans-serif',
}

export function storeStyle(store: Pick<Store, 'theme'> | undefined): CSSProperties {
  const t = store?.theme ?? {}
  return {
    '--bg': t.bg ?? '#f6f5f1',
    '--surface': t.surface ?? '#ffffff',
    '--ink': t.ink ?? '#111827',
    '--accent': t.accent ?? '#f59e0b',
    '--accent2': t.accent2 ?? '#6366f1',
    '--good': dark(t.bg) ? '#86efac' : '#15803d',
    '--bad': dark(t.bg) ? '#fca5a5' : '#b91c1c',
    fontFamily: FONTS[t.font ?? 'sans'],
    background: 'var(--bg)',
    color: 'var(--ink)',
  } as CSSProperties
}

/** Readable text colour on top of an accent colour. */
export function onColor(hex: string): string {
  const h = hex.replace('#', '')
  const n = parseInt(h.length === 3 ? h.replace(/./g, (c) => c + c) : h, 16)
  const r = (n >> 16) & 255
  const g = (n >> 8) & 255
  const b = n & 255
  return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? '#111827' : '#ffffff'
}

function dark(hex?: string): boolean {
  return onColor(hex ?? '#ffffff') === '#ffffff'
}
