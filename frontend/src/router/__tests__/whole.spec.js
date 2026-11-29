import { describe, expect, it } from 'vitest'
import router from '@/router'

const named = (name) => router.getRoutes().find((r) => r.name === name)
const resolved = (path) => router.resolve(path)

describe('rute Buku Utuh', () => {
  it('terdaftar di /seri/:id dan wajib masuk', () => {
    expect(named('whole').path).toBe('/seri/:id')
    expect(resolved('/seri/4').name).toBe('whole')
    expect(resolved('/seri/4').meta.requiresAuth).toBe(true)
  })

  it('tidak khusus tamu atau admin', () => {
    const { meta } = resolved('/seri/4')
    expect(meta.guest).toBeUndefined()
    expect(meta.requiresAdmin).toBeUndefined()
  })

  it('menerima id sebagai properti dan dimuat malas', () => {
    const route = named('whole')
    expect(route.props.default).toBe(true)
    expect(typeof route.components.default).toBe('function')
  })

  it('berada di dalam kerangka sidebar tanpa header dan footer situs', () => {
    const route = resolved('/seri/4')
    expect(route.meta.bare).toBe(true)
    expect(route.matched).toHaveLength(2)
  })
})

describe('halaman anak Buku Utuh', () => {
  it.each([
    ['whole-reader', '/seri/4/baca'],
    ['whole-summary', '/seri/4/rangkuman'],
    ['whole-characters', '/seri/4/tokoh'],
    ['whole-relations', '/seri/4/relasi'],
  ])('%s ada di %s dan wajib masuk', (name, path) => {
    const route = resolved(path)
    expect(route.name).toBe(name)
    expect(route.meta.requiresAuth).toBe(true)
    expect(route.meta.bare).toBe(true)
    expect(route.matched).toHaveLength(2)
  })

  it('halaman tokoh dan relasi memakai mode seri, pembaca memakai id seri', () => {
    const params = { id: '4' }
    expect(named('whole-characters').props.default({ params })).toEqual({ id: '4', series: true })
    expect(named('whole-relations').props.default({ params })).toEqual({ id: '4', series: true })
    expect(named('whole-reader').props.default({ params })).toEqual({ series: '4' })
  })
})
