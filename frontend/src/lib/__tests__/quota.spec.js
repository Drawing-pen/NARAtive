import { describe, expect, it } from 'vitest'
import { summarize } from '@/lib/quota'

const USAGE = (o = {}) => ({ used: 3, monthly_limit: 15, extra_checks: 0, resets_at: '2026-12-01T00:00:00', ...o })

describe('summarize kuota', () => {
  it('tanpa data tidak mengembalikan apa pun', () => {
    expect(summarize(null)).toBeNull()
    expect(summarize(undefined)).toBeNull()
  })

  it('menghitung sisa dari paket', () => {
    expect(summarize(USAGE())).toMatchObject({ unlimited: false, limit: 15, used: 3, monthlyRemaining: 12, extra: 0, total: 12, state: 'ok' })
  })

  it('menggabungkan analisis tambahan ke total', () => {
    expect(summarize(USAGE({ extra_checks: 4 }))).toMatchObject({ monthlyRemaining: 12, extra: 4, total: 16, state: 'ok' })
  })

  it('paket habis tetapi ada tambahan: total sama dengan tambahan', () => {
    expect(summarize(USAGE({ used: 15, extra_checks: 3 }))).toMatchObject({ monthlyRemaining: 0, total: 3, state: 'ok' })
  })

  it.each([
    [{ used: 14 }, 1, 'low'],
    [{ used: 15, extra_checks: 1 }, 1, 'low'],
    [{ used: 13, extra_checks: 0 }, 2, 'ok'],
    [{ used: 15 }, 0, 'out'],
    [{ used: 20 }, 0, 'out'],
  ])('%j memberi total %i dan keadaan %s', (override, total, state) => {
    expect(summarize(USAGE(override))).toMatchObject({ total, state })
  })

  it('pemakaian melebihi batas tidak membuat sisa negatif', () => {
    expect(summarize(USAGE({ used: 99 })).monthlyRemaining).toBe(0)
  })

  it('tanpa batas bulanan: tanpa total dan keadaan unlimited', () => {
    expect(summarize(USAGE({ monthly_limit: null, used: 40 }))).toMatchObject({ unlimited: true, state: 'unlimited', total: null, monthlyRemaining: null, used: 40 })
  })

  it('analisis tambahan yang tidak ada dianggap nol', () => {
    expect(summarize({ used: 1, monthly_limit: 3, resets_at: 'x' }).extra).toBe(0)
  })

  it('membawa waktu reset', () => {
    expect(summarize(USAGE()).resets).toBe('2026-12-01T00:00:00')
  })
})
