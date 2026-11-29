import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const del = vi.fn()

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), post: vi.fn(), put: vi.fn(), delete: (...args) => del(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))
vi.mock('@/lib/auth', () => ({ tierKey: () => 'free' }))

import BookCard from '@/components/BookCard.vue'
import KoleksiPage from '@/pages/KoleksiPage.vue'

const DOC = (status, o = {}) => ({ id: 1, title: `Buku ${status}`, status, page_count: 10, ...o })

function serve(docs) {
  get.mockImplementation(async (url) => {
    if (url === '/documents') return { data: docs }
    if (url === '/collections') return { data: [] }
    if (url === '/billing/overview') return { data: { usage: { used: 0, monthly_limit: 3, extra_checks: 0, resets_at: '2026-12-01T00:00:00' } } }
    throw new Error(`url tak terduga: ${url}`)
  })
}

async function open(docs) {
  serve(docs)
  const w = mount(KoleksiPage, {
    global: {
      stubs: { Icon: true, RouterLink: { template: '<a><slot /></a>' }, SeriesCard: true, SeriesDialog: true, SeriesViewer: true, TierChip: true, BookCard: true },
    },
  })
  await flushPromises()
  return w
}

const dialog = (w) => w.find('[role="alertdialog"]')

beforeEach(() => {
  get.mockReset()
  del.mockReset()
})

describe('kartu buku: tombol hapus atau batalkan analisis', () => {
  const card = (doc) => mount(BookCard, { props: { doc }, global: { stubs: { Icon: true, RouterLink: { template: '<a><slot /></a>' }, AuthImage: true, ProgressLoader: true, RatingBadge: true, StatusChip: true } } })

  it.each(['reading', 'queued', 'analyzing'])('status %s memakai Batalkan analisis', (status) => {
    const button = card(DOC(status)).find('[data-test="remove"]')
    expect(button.attributes('aria-label')).toBe(`Batalkan analisis Buku ${status}`)
    expect(button.attributes('title')).toBe('Batalkan analisis')
  })

  it.each(['done', 'failed', 'not_novel'])('status %s tetap memakai Hapus', (status) => {
    const button = card(DOC(status)).find('[data-test="remove"]')
    expect(button.attributes('aria-label')).toBe(`Hapus Buku ${status}`)
    expect(button.attributes('title')).toBe('Hapus dari koleksi')
  })

  it('tombolnya berupa ikon tanpa latar', () => {
    const classes = card(DOC('done')).find('[data-test="remove"]').classes()
    expect(classes).toContain('icon-btn')
    expect(classes.some((c) => c.startsWith('bg-'))).toBe(false)
  })

  it('menekannya meneruskan dokumen ke atas', async () => {
    const w = card(DOC('analyzing'))
    await w.find('[data-test="remove"]').trigger('click')
    expect(w.emitted('delete')[0][0].status).toBe('analyzing')
  })
})

describe('dialog konfirmasi di Koleksi', () => {
  const ask = async (status) => {
    const w = await open([DOC(status)])
    w.findComponent(BookCard).vm.$emit('delete', DOC(status))
    await flushPromises()
    return w
  }

  it.each(['reading', 'queued', 'analyzing'])('status %s: judul Batalkan analisis ini? dan penjelasan kuota dikembalikan', async (status) => {
    const w = await ask(status)
    expect(dialog(w).find('h2').text()).toBe('Batalkan analisis ini?')
    expect(w.find('[data-test="cancel-text"]').text()).toContain('Kuota analisis yang sudah terpakai untuk e-book ini dikembalikan.')
    expect(dialog(w).text()).toContain('Ya, batalkan')
    expect(dialog(w).text()).not.toContain('Ya, hapus')
  })

  it.each(['done', 'failed', 'not_novel'])('status %s: tetap Hapus e-book ini? tanpa janji kuota', async (status) => {
    const w = await ask(status)
    expect(dialog(w).find('h2').text()).toBe('Hapus e-book ini?')
    expect(w.find('[data-test="cancel-text"]').exists()).toBe(false)
    expect(dialog(w).text()).toContain('Ya, hapus')
    expect(dialog(w).text()).toContain('dihapus permanen')
  })

  it('membatalkan memanggil penghapusan dan kartu hilang dari daftar', async () => {
    del.mockResolvedValue({})
    const w = await ask('analyzing')
    const yes = dialog(w).findAll('button').find((b) => b.text().includes('Ya, batalkan'))
    await yes.trigger('click')
    await flushPromises()
    expect(del).toHaveBeenCalledWith('/documents/1')
    expect(dialog(w).exists()).toBe(false)
    expect(w.findAllComponents(BookCard)).toHaveLength(0)
  })

  it('kegagalan menampilkan pesan dan dialog tetap terbuka', async () => {
    del.mockRejectedValue(Object.assign(new Error('x'), { response: { status: 500, data: { detail: 'Gagal.' } } }))
    const w = await ask('queued')
    await dialog(w).findAll('button').find((b) => b.text().includes('Ya, batalkan')).trigger('click')
    await flushPromises()
    expect(dialog(w).exists()).toBe(true)
    expect(dialog(w).text()).toContain('Gagal.')
  })

  it('tombol Batal menutup dialog tanpa memanggil server', async () => {
    const w = await ask('reading')
    await dialog(w).findAll('button').find((b) => b.text() === 'Batal').trigger('click')
    expect(dialog(w).exists()).toBe(false)
    expect(del).not.toHaveBeenCalled()
  })
})
