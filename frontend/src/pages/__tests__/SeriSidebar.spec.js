import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const tier = vi.hoisted(() => ({ allowed: true }))
vi.mock('@/lib/api', () => ({ default: { get: (...args) => get(...args) } }))
vi.mock('@/lib/auth', () => ({ hasTier: () => tier.allowed }))
vi.mock('vue-router', () => ({ useRoute: () => ({ fullPath: '/seri/4' }) }))

import SeriSidebar from '@/pages/SeriSidebar.vue'

const WHOLE = {
  name: 'Trilogi Bulan', rating: 'Mature', page_count: 640, part_count: 2,
  parts: [{ id: 11, position: 1, title: 'Bulan Satu' }, { id: 12, position: 2, title: 'Bulan Dua' }],
}

const NavbarStub = { props: { id: String, doc: Object, series: Boolean, parts: Array }, template: '<nav data-test="navbar">{{ doc.title }}|{{ series }}|{{ parts.length }}</nav>' }

function open() {
  return mount(SeriSidebar, {
    props: { id: '4' },
    global: { stubs: { Icon: true, Navbar: NavbarStub, RouterLink: { template: '<a><slot /></a>' }, RouterView: { template: '<div data-test="view" />' } } },
  })
}

beforeEach(() => {
  get.mockReset()
  tier.allowed = true
  get.mockResolvedValue({ data: WHOLE })
})

describe('kerangka Buku Utuh', () => {
  it('memuat hasil gabungan untuk judul dan daftar bagian di sidebar', async () => {
    const w = open()
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/collections/4/whole')
    expect(w.find('[data-test="navbar"]').text()).toBe('Trilogi Bulan|true|2')
    expect(w.find('[data-test="view"]').exists()).toBe(true)
  })

  it('bilah atas mobile memuat nama seri', async () => {
    const w = open()
    await flushPromises()
    expect(w.text()).toContain('Trilogi Bulan')
  })

  it('gagal memuat tetap menampilkan kerangka dengan nama bawaan', async () => {
    get.mockRejectedValue(new Error('mati'))
    const w = open()
    await flushPromises()
    expect(w.find('[data-test="navbar"]').text()).toBe('Buku Utuh|true|0')
    expect(w.find('[data-test="view"]').exists()).toBe(true)
  })

  it('pengguna non-High tidak memanggil server', async () => {
    tier.allowed = false
    const w = open()
    await flushPromises()
    expect(get).not.toHaveBeenCalled()
    expect(w.find('[data-test="view"]').exists()).toBe(true)
  })

  it('tombol menu membuka dan menutup sidebar di layar kecil', async () => {
    const w = open()
    await flushPromises()
    expect(w.findAll('[data-test="navbar"]')).toHaveLength(1)
    await w.find('button[aria-label="Buka menu seri"]').trigger('click')
    expect(w.findAll('[data-test="navbar"]')).toHaveLength(2)
    await w.find('button[aria-label="Tutup menu"]').trigger('click')
    expect(w.findAll('[data-test="navbar"]')).toHaveLength(1)
  })
})
