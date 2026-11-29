export function summarize(usage) {
  if (!usage) return null
  const extra = usage.extra_checks ?? 0
  if (usage.monthly_limit === null || usage.monthly_limit === undefined) {
    return { unlimited: true, state: 'unlimited', used: usage.used, extra, total: null, monthlyRemaining: null, limit: null, resets: usage.resets_at }
  }
  const monthlyRemaining = Math.max(0, usage.monthly_limit - usage.used)
  const total = monthlyRemaining + extra
  const state = total === 0 ? 'out' : total === 1 ? 'low' : 'ok'
  return { unlimited: false, state, used: usage.used, extra, total, monthlyRemaining, limit: usage.monthly_limit, resets: usage.resets_at }
}
