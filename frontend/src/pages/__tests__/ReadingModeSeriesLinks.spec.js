import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('@/lib/api', () => ({
  default: { get: () => new Promise(() => {}) },
  errorMessage: (e, fallback) => fallback,
}))

import ReadingModePage from '@/pages/ReadingModePage.vue'

const seen = []
const RouterLink = {
  props: ['to'],
  setup(props) {
    seen.push(props.to)
    if (props.to?.params && 'id' in props.to.params && !props.to.params.id) throw new Error('Missing required param "id"')
  },
  template: '<a><slot /></a>',
}

describe('mode baca seri saat bagian belum termuat', () => {
  it('tidak membuat tautan dengan id kosong sehingga halaman tidak crash', () => {
    seen.length = 0
    expect(() => mount(ReadingModePage, { props: { series: '9' }, global: { stubs: { Icon: true, RouterLink } } })).not.toThrow()
    expect(seen.filter((to) => to?.name === 'sensitivity')).toEqual([])
  })

  it('buku tunggal tetap punya tautan Sensitivitas', () => {
    seen.length = 0
    mount(ReadingModePage, { props: { id: '7' }, global: { stubs: { Icon: true, RouterLink } } })
    expect(seen.some((to) => to?.name === 'sensitivity' && to.params.id === '7')).toBe(true)
  })
})
