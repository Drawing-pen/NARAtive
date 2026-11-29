import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('@/lib/auth', () => ({ auth: { user: { name: 'Rana', email: 'rana@example.com' } }, hasTier: () => true, logout: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))

import Navbar from '@/components/Navbar.vue'

const DOC = { title: 'Trilogi Bulan', status: 'done', rating: 'Mature', page_count: 640, part_count: 3 }
const PARTS = [
  { id: 11, position: 1, title: 'Bulan Satu' },
  { id: 12, position: 2, title: 'Bulan Dua' },
]

function bar(props = {}) {
  return mount(Navbar, {
    props: { id: '4', doc: DOC, series: true, parts: PARTS, ...props },
    global: {
      stubs: {
        Icon: true,
        RatingBadge: true,
        TierChip: true,
        UserAvatar: true,
        Logo: true,
        RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' },
      },
    },
  })
}

const targets = (w) => w.findAll('a[data-to]').map((a) => JSON.parse(a.attributes('data-to')))
const item = (w, text) => w.findAll('a').find((a) => a.text().includes(text))

describe('menu Buku Utuh', () => {
  it('menampilkan nama seri, jumlah bagian, dan halaman', () => {
    const w = bar()
    expect(w.text()).toContain('Trilogi Bulan')
    expect(w.find('[data-test="part-count"]').text()).toContain('3 bagian')
    expect(w.text()).toContain('640 halaman')
  })

  it('menu utama menuju halaman seri', () => {
    const names = targets(bar()).map((t) => t.name)
    for (const name of ['whole', 'whole-reader', 'whole-summary', 'whole-characters', 'whole-relations']) expect(names).toContain(name)
    expect(names).not.toContain('sensitivity')
  })

  it('semua tautan menu memakai id seri', () => {
    for (const t of targets(bar()).filter((x) => String(x.name).startsWith('whole'))) expect(t.params).toEqual({ id: '4' })
  })

  it('tidak ada gembok pada menu seri', () => {
    expect(bar().findAll('[data-test="lock"]')).toHaveLength(0)
  })

  it('daftar bagian seri menaut ke hasil tiap bagian', () => {
    const w = bar()
    const nav = w.find('[data-test="parts-nav"]')
    expect(nav.text()).toContain('Bulan Satu')
    expect(JSON.parse(item(nav, 'Bulan Dua').attributes('data-to'))).toEqual({ name: 'document', params: { id: 12 } })
  })

  it('tanpa daftar bagian, bagian seri disembunyikan', () => {
    expect(bar({ parts: [] }).find('[data-test="parts-nav"]').exists()).toBe(false)
  })

  it('tanpa peringkat, lencana tidak ditampilkan', () => {
    const w = mount(Navbar, {
      props: { id: '4', doc: { title: 'Buku Utuh', status: 'done' }, series: true },
      global: { stubs: { Icon: true, RatingBadge: { template: '<span data-test="badge" />' }, TierChip: true, UserAvatar: true, Logo: true, RouterLink: { props: ['to'], template: '<a><slot /></a>' } } },
    })
    expect(w.find('[data-test="badge"]').exists()).toBe(false)
  })
})

describe('menu buku biasa tidak berubah', () => {
  it('memakai rute dokumen dan profil sensitivitas', () => {
    const w = mount(Navbar, {
      props: { id: '3', doc: { title: 'Buku Uji', status: 'done', rating: 'Teen', page_count: 20 } },
      global: { stubs: { Icon: true, RatingBadge: true, TierChip: true, UserAvatar: true, Logo: true, RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } } },
    })
    const names = targets(w).map((t) => t.name)
    expect(names).toContain('document')
    expect(names).toContain('sensitivity')
    expect(names).not.toContain('whole')
    expect(w.find('[data-test="parts-nav"]').exists()).toBe(false)
  })
})

describe('tautan kembali ke seri pada menu satu buku', () => {
  const single = (parent) =>
    mount(Navbar, {
      props: { id: '11', doc: { title: 'Bulan Satu', status: 'done', rating: 'Teen', page_count: 20 }, parent },
      global: { stubs: { Icon: true, RatingBadge: true, TierChip: true, UserAvatar: true, Logo: true, RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } } },
    })

  it('High: tombol Kembali ke Buku Utuh dengan nama seri menuju halaman seri', () => {
    const link = single({ id: 4, name: 'Trilogi Bulan', whole: true }).find('[data-test="parent-link"]')
    expect(link.text()).toBe('Kembali ke Buku Utuh: Trilogi Bulan')
    expect(JSON.parse(link.attributes('data-to'))).toEqual({ name: 'whole', params: { id: 4 } })
  })

  it('bukan High: tombol menuju Koleksi', () => {
    const link = single({ id: 4, name: 'Trilogi Bulan', whole: false }).find('[data-test="parent-link"]')
    expect(link.text()).toBe('Lihat seri di Koleksi: Trilogi Bulan')
    expect(JSON.parse(link.attributes('data-to'))).toEqual({ name: 'library' })
  })

  it('tanpa nama seri, teks tidak memakai titik dua', () => {
    expect(single({ id: 4, name: '', whole: true }).find('[data-test="parent-link"]').text()).toBe('Kembali ke Buku Utuh')
  })

  it('buku tanpa seri tidak punya tombol', () => {
    expect(single(null).find('[data-test="parent-link"]').exists()).toBe(false)
  })
})
