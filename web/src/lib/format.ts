export const money = (n: number, digits = 2) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(n)

export const pct = (n: number | null | undefined, digits = 1) =>
  n == null || Number.isNaN(n) ? 'n/a' : `${(n * 100).toFixed(digits)}%`

export const num = (n: number | null | undefined, digits = 0) =>
  n == null ? 'n/a' : new Intl.NumberFormat('en-US', { maximumFractionDigits: digits }).format(n)

export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export const hourLabel = (h: number) => `${String(h).padStart(2, '0')}:00`

/** JS getDay() is Sun=0; the API uses Mon=0. */
export const weekdayOf = (d: Date) => (d.getDay() + 6) % 7

export function bucketOf(h: number): 'morning' | 'afternoon' | 'evening' | 'night' {
  if (h >= 5 && h < 12) return 'morning'
  if (h >= 12 && h < 17) return 'afternoon'
  if (h >= 17 && h < 23) return 'evening'
  return 'night'
}

export function hashString(s: string): number {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

export const titleCase = (s: string) =>
  s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export const timeAgo = (unixSeconds: number, now = Date.now() / 1000) => {
  const d = Math.max(0, now - unixSeconds)
  if (d < 60) return 'just now'
  if (d < 3600) return `${Math.floor(d / 60)} min ago`
  if (d < 86400) return `${Math.floor(d / 3600)} h ago`
  return `${Math.floor(d / 86400)} d ago`
}
