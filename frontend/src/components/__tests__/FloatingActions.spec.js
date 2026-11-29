import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import FloatingActions from '@/components/FloatingActions.vue'

function open() {
  return mount(FloatingActions, { global: { stubs: { Icon: true } } })
}

function scrollTo(y) {
  Object.defineProperty(window, 'scrollY', { value: y, configurable: true })
  window.dispatchEvent(new Event('scroll'))
}

beforeEach(() => {
  Object.defineProperty(window, 'scrollY', { value: 0, configurable: true })
  window.scrollTo = vi.fn()
})
afterEach(() => vi.restoreAllMocks())

describe('tombol mengambang', () => {
  it('selalu memuat tombol WhatsApp ke nomor kontak di tab baru', () => {
    const link = open().find('[data-test="floating-contact"]')
    expect(link.attributes('href')).toMatch(/^https:\/\/wa\.me\/628998361384\?text=/)
    expect(link.attributes('target')).toBe('_blank')
    expect(link.attributes('rel')).toContain('noopener')
    expect(link.attributes('aria-label')).toContain('WhatsApp')
  })

  it('tombol gulir ke atas tersembunyi di bagian atas halaman', () => {
    expect(open().find('[data-test="scroll-top"]').exists()).toBe(false)
  })

  it('tombol gulir ke atas muncul setelah halaman digulir lebih dari 300 px', async () => {
    const w = open()
    scrollTo(301)
    await w.vm.$nextTick()
    expect(w.find('[data-test="scroll-top"]').exists()).toBe(true)
  })

  it('tepat 300 px belum memunculkannya', async () => {
    const w = open()
    scrollTo(300)
    await w.vm.$nextTick()
    expect(w.find('[data-test="scroll-top"]').exists()).toBe(false)
  })

  it('menggulir kembali ke atas lagi menyembunyikannya', async () => {
    const w = open()
    scrollTo(900)
    await w.vm.$nextTick()
    scrollTo(10)
    await w.vm.$nextTick()
    expect(w.find('[data-test="scroll-top"]').exists()).toBe(false)
  })

  it('menekannya menggulir halus ke atas', async () => {
    const w = open()
    scrollTo(900)
    await w.vm.$nextTick()
    await w.find('[data-test="scroll-top"]').trigger('click')
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 0, behavior: 'smooth' })
  })

  it('bila halaman sudah tergulir saat dimuat, tombol langsung muncul', async () => {
    Object.defineProperty(window, 'scrollY', { value: 800, configurable: true })
    const w = open()
    await w.vm.$nextTick()
    expect(w.find('[data-test="scroll-top"]').exists()).toBe(true)
  })

  it('berada di bawah lapisan dialog dan tidak menghalangi klik di sekitarnya', () => {
    const root = open().find('[data-test="floating-actions"]')
    expect(root.classes()).toContain('z-40')
    expect(root.classes()).toContain('pointer-events-none')
    expect(open().find('[data-test="floating-contact"]').classes()).toContain('pointer-events-auto')
  })

  it('berada cukup tinggi agar tidak tertutup lencana Netlify di pojok kanan bawah', () => {
    const classes = open().find('[data-test="floating-actions"]').classes()
    expect(classes).toContain('bottom-20')
    expect(classes).toContain('sm:bottom-20')
    expect(classes).not.toContain('bottom-4')
    expect(classes).not.toContain('sm:bottom-6')
  })

  it('pendengar gulir dilepas saat komponen dibongkar', () => {
    const remove = vi.spyOn(window, 'removeEventListener')
    open().unmount()
    expect(remove).toHaveBeenCalledWith('scroll', expect.any(Function))
  })

  it('terpasang di aplikasi sehingga tampil di semua halaman', async () => {
    const source = (await import('@/App.vue?raw')).default
    expect(source).toContain('<FloatingActions />')
    expect(source).not.toMatch(/<FloatingActions[^>]*v-if/)
  })
})
