import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const tier = vi.hoisted(() => ({ allowed: true }))
const push = vi.hoisted(() => vi.fn())
const upgrade = vi.hoisted(() => vi.fn())

vi.mock('@/lib/auth', () => ({ hasTier: () => tier.allowed }))
vi.mock('@/lib/upgrade', () => ({ showUpgrade: (...args) => upgrade(...args) }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

import SeriesViewer from '@/components/SeriesViewer.vue'

const GROUP = {
  id: 9,
  name: 'Trilogi Bulan',
  books: [
    { id: 1, title: 'Satu' },
    { id: 2, title: 'Dua' },
  ],
}

function open(group = GROUP) {
  return mount(SeriesViewer, { props: { group }, global: { stubs: { Icon: true, BookCard: { props: ['doc'], template: '<li data-test="book">{{ doc.title }}</li>' } } } })
}

const button = (w) => w.find('[data-test="whole"]')

beforeEach(() => {
  push.mockReset()
  upgrade.mockReset()
  tier.allowed = true
})

describe('penampil seri: tombol Buku Utuh', () => {
  it('menampilkan tombol dengan tulisan Satukan jadi Buku Utuh', () => {
    expect(button(open()).text()).toBe('Satukan jadi Buku Utuh')
  })

  it('pengguna High dibawa ke halaman Buku Utuh seri itu', async () => {
    await button(open()).trigger('click')
    expect(push).toHaveBeenCalledWith({ name: 'whole', params: { id: 9 } })
    expect(upgrade).not.toHaveBeenCalled()
  })

  it('pengguna selain High melihat ajakan paket High dan tidak berpindah halaman', async () => {
    tier.allowed = false
    await button(open()).trigger('click')
    expect(push).not.toHaveBeenCalled()
    expect(upgrade).toHaveBeenCalledTimes(1)
    expect(upgrade.mock.calls[0][0].tier).toBe('high')
    expect(upgrade.mock.calls[0][0].message).toContain('khusus pengguna High Tier')
  })

  it('tombol tetap terlihat untuk semua paket supaya fiturnya dikenali', () => {
    tier.allowed = false
    expect(button(open()).exists()).toBe(true)
  })

  it('tombol lain di penampil seri tetap ada dan berfungsi', async () => {
    const w = open()
    expect(w.text()).toContain('Ubah seri')
    await w.findAll('button').find((b) => b.text().includes('Ubah seri')).trigger('click')
    expect(w.emitted('edit')[0]).toEqual([GROUP])
  })

  it('daftar buku seri tetap tampil berurutan', () => {
    expect(open().findAll('[data-test="book"]').map((b) => b.text())).toEqual(['Satu', 'Dua'])
  })
})
