import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import OfflineBanner from '@/components/OfflineBanner.vue'
import { network } from '@/lib/network'

const open = () => mount(OfflineBanner, { global: { stubs: { Icon: true } } })

beforeEach(() => {
  network.online = true
  network.justBack = false
  network.notice = ''
})

describe('spanduk koneksi', () => {
  it('saat online dan tanpa pemberitahuan tidak menampilkan apa pun', () => {
    const w = open()
    expect(w.find('[data-test="offline"]').exists()).toBe(false)
    expect(w.find('[data-test="back-online"]').exists()).toBe(false)
    expect(w.find('[data-test="notice"]').exists()).toBe(false)
  })

  it('saat offline menampilkan pesan tidak ada koneksi sebagai peringatan', async () => {
    const w = open()
    network.online = false
    await w.vm.$nextTick()
    const banner = w.find('[data-test="offline"]')
    expect(banner.text()).toContain('Tidak ada koneksi internet')
    expect(banner.attributes('role')).toBe('alert')
  })

  it('setelah koneksi kembali menampilkan Koneksi kembali dan menyembunyikan peringatan', async () => {
    const w = open()
    network.online = false
    await w.vm.$nextTick()
    network.online = true
    network.justBack = true
    await w.vm.$nextTick()
    expect(w.find('[data-test="offline"]').exists()).toBe(false)
    expect(w.find('[data-test="back-online"]').text()).toBe('Koneksi kembali.')
  })

  it('pemberitahuan gagal membuka halaman tampil dan bisa ditutup', async () => {
    const w = open()
    network.notice = 'Halaman ini belum bisa dibuka karena koneksi terputus.'
    await w.vm.$nextTick()
    expect(w.find('[data-test="notice"]').text()).toContain('belum bisa dibuka')
    await w.find('[data-test="dismiss-notice"]').trigger('click')
    expect(w.find('[data-test="notice"]').exists()).toBe(false)
  })

  it('peringatan offline dan pemberitahuan bisa tampil bersamaan', async () => {
    const w = open()
    network.online = false
    network.notice = 'Gagal.'
    await w.vm.$nextTick()
    expect(w.find('[data-test="offline"]').exists()).toBe(true)
    expect(w.find('[data-test="notice"]').exists()).toBe(true)
  })

  it('tidak menghalangi klik pada halaman di bawahnya kecuali pada spanduknya', () => {
    expect(open().find('[data-test="network-banners"]').classes()).toContain('pointer-events-none')
  })
})
