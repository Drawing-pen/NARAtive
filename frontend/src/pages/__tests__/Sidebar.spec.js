import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const tier = vi.hoisted(() => ({ allowed: true }))
vi.mock('@/lib/api', () => ({ default: { get: (...args) => get(...args) } }))
vi.mock('@/lib/auth', () => ({ hasTier: () => tier.allowed }))
vi.mock('vue-router', () => ({ useRoute: () => ({ fullPath: '/buku/11' }) }))

import Sidebar from '@/pages/Sidebar.vue'

const NavbarStub = { props: ['id', 'doc', 'parent'], template: '<nav data-test="navbar">{{ JSON.stringify(parent) }}</nav>' }

function serve({ doc = { id: 11, title: 'Bulan Satu', collection_id: 4 }, collections = [{ id: 4, name: 'Trilogi Bulan', document_ids: [11, 12] }], collectionsError = null } = {}) {
  get.mockImplementation(async (url) => {
    if (url === '/documents/11') return { data: doc }
    if (url === '/collections') {
      if (collectionsError) throw collectionsError
      return { data: collections }
    }
    throw new Error(`url tak terduga: ${url}`)
  })
}

function open() {
  return mount(Sidebar, {
    props: { id: '11' },
    global: { stubs: { Icon: true, Navbar: NavbarStub, RouterLink: { template: '<a><slot /></a>' }, RouterView: { template: '<div />' } } },
  })
}

const parentOf = (w) => JSON.parse(w.find('[data-test="navbar"]').text())

beforeEach(() => {
  get.mockReset()
  tier.allowed = true
  serve()
})

describe('kerangka satu buku: tautan ke seri', () => {
  it('buku dalam seri High mendapat tautan ke Buku Utuh dengan nama seri', async () => {
    const w = open()
    await flushPromises()
    expect(parentOf(w)).toEqual({ id: 4, name: 'Trilogi Bulan', whole: true })
  })

  it('buku dalam seri non-High mendapat tautan ke Koleksi', async () => {
    tier.allowed = false
    const w = open()
    await flushPromises()
    expect(parentOf(w)).toEqual({ id: 4, name: 'Trilogi Bulan', whole: false })
  })

  it('buku tanpa seri tidak mendapat tautan dan daftar seri tidak diminta', async () => {
    serve({ doc: { id: 11, title: 'Sendiri', collection_id: null } })
    const w = open()
    await flushPromises()
    expect(w.find('[data-test="navbar"]').text()).toBe('null')
    expect(get).not.toHaveBeenCalledWith('/collections')
  })

  it('gagal memuat daftar seri tetap memberi tautan tanpa nama', async () => {
    serve({ collectionsError: new Error('mati') })
    const w = open()
    await flushPromises()
    expect(parentOf(w)).toEqual({ id: 4, name: '', whole: true })
  })

  it('seri yang tidak ada di daftar memberi tautan tanpa nama', async () => {
    serve({ collections: [] })
    const w = open()
    await flushPromises()
    expect(parentOf(w).name).toBe('')
  })
})
