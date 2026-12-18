import { useCallback } from 'react'

export type Theme = 'light' | 'dark'

/** The platform pages are light only; the hook is kept so callers stay unchanged. */
export function useTheme(): [Theme, () => void] {
  const toggle = useCallback(() => undefined, [])
  return ['light', toggle]
}
