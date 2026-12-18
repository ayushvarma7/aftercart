export const POLICY_COLORS: Record<string, string> = {
  random: '#9ca3af',
  popularity: '#f59e0b',
  logistic: '#0ea5e9',
  gbm: '#f97316',
  eps_greedy: '#a855f7',
  lin_ts: '#16a34a',
  lin_ts_cold: '#14b8a6',
  lin_ts_discounted: '#e11d48',
}
export const colorFor = (p: string) => POLICY_COLORS[p] ?? '#475569'
