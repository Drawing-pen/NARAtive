import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
const tier = vi.hoisted(() => ({ allowed: true }))

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), post: (...args) => post(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))
vi.mock('@/lib/auth', () => ({ hasTier: () => tier.allowed }))

import WholeSummaryPage from '@/pages/WholeSummaryPage.vue'

const SUMMARY = (o = {}) => ({
  status: null, overall: null, at: null, outdated: false, ready: true,
  parts: [
    { id: 11, position: 1, title: 'Bulan Bagian Satu', status: 'done', has_summary: true },
    { id: 12, position: 2, title: 'Bulan Bagian Dua', status: 'done', has_summary: true },
    { id: 13, position: 3, title: 'Bulan Bagian Tiga', status: 'done', has_summary: true },
  ],
  ...o,
})

function serve({ summary = SUMMARY(), summaryError = null } = {}) {
  get.mockImplementation(async () => {
    if (summaryError) throw summaryError
    return { data: summary }
  })
}

const stubs = { Icon: true, RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' }, TierLock: { props: ['tier', 'title'], template: '<div data-test="lock">{{ tier }} {{ title }}</div>' } }

async function open(id = '4') {
  const wrapper = mount(WholeSummaryPage, { props: { id }, global: { stubs } })
  await flushPromises()
  return wrapper
}

const fail = (status, detail) => Object.assign(new Error('x'), { response: { status, data: { detail } } })

beforeEach(() => {
  get.mockReset()
  post.mockReset()
  tier.allowed = true
  serve()
})

describe('rangkuman gabungan', () => {
  const section = (w) => w.find('[data-test="summary-section"]')

  it('memuat status rangkuman seri yang dipilih', async () => {
    await open('4')
    expect(get).toHaveBeenCalledWith('/collections/4/whole/summary')
  })

  it('siap tanpa rangkuman: menawarkan tombol buat dan menyatakan belum ada rangkuman', async () => {
    const w = await open()
    expect(section(w).text()).toContain('Belum ada rangkuman gabungan untuk seri ini.')
    const button = w.find('[data-test="summary-create"]')
    expect(button.text()).toBe('Buat rangkuman gabungan')
    expect(button.attributes('disabled')).toBeUndefined()
  })

  it('menekan tombol mengirim permintaan dan menampilkan keadaan berjalan', async () => {
    post.mockResolvedValue({ data: SUMMARY({ status: 'running' }) })
    const w = await open()
    await w.find('[data-test="summary-create"]').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/collections/4/whole/summary')
    expect(w.find('[data-test="summary-running"]').text()).toContain('Menyusun rangkuman gabungan')
    expect(w.find('[data-test="summary-create"]').attributes('disabled')).toBeDefined()
  })

  it('selama berjalan halaman memuat ulang status tiap tiga detik sampai selesai', async () => {
    vi.useFakeTimers()
    try {
      serve({ summary: SUMMARY({ status: 'running' }) })
      const w = await open()
      expect(w.find('[data-test="summary-running"]').exists()).toBe(true)
      serve({ summary: SUMMARY({ status: 'done', overall: 'Rangkuman jadi.', at: '2026-11-27T09:00:00' }) })
      await vi.advanceTimersByTimeAsync(3000)
      await flushPromises()
      expect(w.find('[data-test="summary-running"]').exists()).toBe(false)
      expect(w.find('[data-test="summary-text"]').text()).toBe('Rangkuman jadi.')
      const before = get.mock.calls.length
      await vi.advanceTimersByTimeAsync(9000)
      expect(get.mock.calls.length).toBe(before)
    } finally {
      vi.useRealTimers()
    }
  })

  it('rangkuman selesai tampil dengan waktu dan tombol buat ulang', async () => {
    serve({ summary: SUMMARY({ status: 'done', overall: 'Raib dan Seli pulang.', at: '2026-11-27T09:00:00' }) })
    const w = await open()
    expect(w.find('[data-test="summary-text"]').text()).toBe('Raib dan Seli pulang.')
    expect(section(w).text()).toContain('Dibuat')
    expect(w.find('[data-test="summary-create"]').text()).toBe('Buat ulang')
    expect(w.find('[data-test="summary-outdated"]').exists()).toBe(false)
  })

  it('rangkuman usang diberi catatan', async () => {
    serve({ summary: SUMMARY({ status: 'done', overall: 'Lama.', at: '2026-11-27T09:00:00', outdated: true }) })
    expect((await open()).find('[data-test="summary-outdated"]').text()).toBe('Seri berubah sejak rangkuman ini dibuat. Buat ulang agar sesuai.')
  })

  it('belum siap: daftar bagian yang kurang dan tombol terkunci', async () => {
    serve({
      summary: SUMMARY({
        ready: false,
        parts: [
          { id: 11, position: 1, title: 'Bulan Bagian Satu', status: 'done', has_summary: true },
          { id: 12, position: 2, title: 'Bulan Bagian Dua', status: 'done', has_summary: false },
          { id: 13, position: 3, title: 'Bulan Bagian Tiga', status: 'analyzing', has_summary: false },
        ],
      }),
    })
    const w = await open()
    expect(w.findAll('[data-test="missing-part"]').map((r) => `${r.find('a').text()} ${r.find('span').text()}`)).toEqual(['Bulan Bagian Dua belum punya rangkuman', 'Bulan Bagian Tiga belum selesai dianalisis'])
    expect(w.find('[data-test="summary-create"]').attributes('disabled')).toBeDefined()
    expect(w.find('[data-test="summary-missing"]').text()).toContain('Selesaikan dulu bagian berikut')
  })

  it('tautan bagian yang kurang menuju halaman rangkuman bagian itu', async () => {
    serve({ summary: SUMMARY({ ready: false, parts: [{ id: 12, position: 1, title: 'Bulan Bagian Dua', status: 'done', has_summary: false }] }) })
    const w = mount(WholeSummaryPage, { props: { id: '4' }, global: { stubs } })
    await flushPromises()
    expect(JSON.parse(w.find('[data-test="missing-part"] a').attributes('data-to'))).toEqual({ name: 'summary', params: { id: 12 } })
  })

  it('gagal: pesan ramah, tombol coba lagi, dan rangkuman lama tetap tampil', async () => {
    serve({ summary: SUMMARY({ status: 'failed', overall: 'Rangkuman lama.', at: '2026-11-26T09:00:00' }) })
    const w = await open()
    expect(w.find('[data-test="summary-failed"]').text()).toContain('Rangkuman gabungan gagal dibuat')
    expect(w.find('[data-test="summary-text"]').text()).toBe('Rangkuman lama.')
    expect(w.find('[data-test="summary-create"]').text()).toBe('Coba lagi')
  })

  it('gagal tanpa rangkuman lama tidak menampilkan kalimat belum ada rangkuman', async () => {
    serve({ summary: SUMMARY({ status: 'failed' }) })
    const w = await open()
    expect(section(w).text()).not.toContain('Belum ada rangkuman gabungan')
    expect(w.find('[data-test="summary-failed"]').exists()).toBe(true)
  })

  it('galat dari server saat memulai ditampilkan apa adanya', async () => {
    post.mockRejectedValue(fail(503, 'Layanan rangkuman belum diatur di server (GEMINI_API_KEY kosong).'))
    const w = await open()
    await w.find('[data-test="summary-create"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="summary-action-error"]').text()).toBe('Layanan rangkuman belum diatur di server (GEMINI_API_KEY kosong).')
  })

  it('galat tanpa pesan memakai pesan umum', async () => {
    post.mockRejectedValue(new Error('mati'))
    const w = await open()
    await w.find('[data-test="summary-create"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="summary-action-error"]').text()).toBe('Gagal memulai rangkuman gabungan.')
  })

  it('status yang gagal dimuat menampilkan pesan dan tombol coba lagi yang memuat ulang', async () => {
    serve({ summaryError: new Error('mati') })
    const w = await open()
    expect(w.find('[data-test="summary-error"]').text()).toContain('Gagal memuat rangkuman gabungan.')
    serve()
    await w.find('[data-test="summary-error"] button').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="summary-error"]').exists()).toBe(false)
    expect(w.find('[data-test="summary-create"]').exists()).toBe(true)
  })

})

describe('akses halaman rangkuman gabungan', () => {
  it('pengguna non-High melihat kartu terkunci tanpa memanggil server', async () => {
    tier.allowed = false
    const w = await open()
    expect(w.find('[data-test="lock"]').text()).toContain('high')
    expect(get).not.toHaveBeenCalled()
  })

  it('seri yang tidak ditemukan menampilkan pesan dan tombol ke koleksi', async () => {
    serve({ summaryError: fail(404, 'Koleksi tidak ditemukan.') })
    const w = await open()
    expect(w.find('[data-test="missing"]').text()).toContain('Seri tidak ditemukan')
  })
})
