import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const tier = vi.hoisted(() => ({ allowed: true }))

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))
vi.mock('@/lib/auth', () => ({ hasTier: () => tier.allowed }))

import BukuUtuhPage from '@/pages/BukuUtuhPage.vue'

const WHOLE = (o = {}) => ({
  id: 4, name: 'Trilogi Bulan', part_count: 3, page_count: 640, chapter_count: 21, paragraph_count: 900,
  rating: 'Mature', age_range: '17+', adult_percent: 6.4, heaviness: 42.5,
  dimensions: [
    { key: 'violence', label: 'Kekerasan', percent: 4.2, paragraphs: 38, threshold: 0.8 },
    { key: 'sexual', label: 'Konten seksual', percent: 1.0, paragraphs: 9, threshold: 0.5 },
    { key: 'profanity', label: 'Bahasa kasar', percent: 12.5, paragraphs: 112, threshold: 0.5 },
  ],
  reasons: ['Konten seksual 1,0% paragraf (9 paragraf) mencapai batas Mature: minimal 1% dan 2 paragraf.'],
  note: 'Bahasa kasar ditampilkan sebagai informasi dan tidak dihitung dalam rating maupun persentase konten dewasa.',
  parts: [
    { id: 11, position: 1, title: 'Bulan Bagian Satu', page_count: 200, paragraph_count: 300, status: 'done', rating: 'Teen', age_range: '13+', adult_percent: 3.1, heaviness: 40 },
    { id: 12, position: 2, title: 'Bulan Bagian Dua', page_count: 220, paragraph_count: 300, status: 'done', rating: 'Teen', age_range: '13+', adult_percent: 5.5, heaviness: 44 },
    { id: 13, position: 3, title: 'Bulan Bagian Tiga', page_count: 220, paragraph_count: 300, status: 'done', rating: 'General', age_range: 'Semua umur', adult_percent: 0, heaviness: null },
  ],
  ...o,
})

function serve({ whole = WHOLE(), wholeError = null } = {}) {
  get.mockImplementation(async () => {
    if (wholeError) throw wholeError
    return { data: whole }
  })
}

const wholeCalls = () => get.mock.calls

async function open(id = '4') {
  const wrapper = mount(BukuUtuhPage, {
    props: { id },
    global: { stubs: { Icon: true, RouterLink: { props: ['to'], template: '<a><slot /></a>' }, RatingBadge: { props: ['rating'], template: '<span data-test="badge">{{ rating }}</span>' }, TierLock: { props: ['title', 'text', 'tier'], template: '<div data-test="lock">{{ tier }} {{ title }}</div>' } } },
  })
  await flushPromises()
  return wrapper
}

const fail = (status, detail) => Object.assign(new Error('x'), { response: { status, data: { detail } } })

beforeEach(() => {
  get.mockReset()
  tier.allowed = true
  serve()
})

describe('halaman Buku Utuh', () => {
  it('memanggil endpoint seri yang dipilih', async () => {
    await open('4')
    expect(wholeCalls()).toHaveLength(1)
    expect(get).toHaveBeenCalledWith('/collections/4/whole')
  })

  it('menampilkan nama seri, label Buku Utuh, dan jumlah total', async () => {
    const w = await open()
    expect(w.find('h1').text()).toBe('Trilogi Bulan')
    expect(w.text()).toContain('Buku Utuh')
    expect(w.find('[data-test="totals"]').text()).toBe('3 bagian · 640 halaman · 21 bab · 900 paragraf')
  })

  it('menampilkan rating gabungan beserta rentang usia dan catatan rating', async () => {
    const w = await open()
    expect(w.find('[data-test="badge"]').text()).toBe('Mature')
    expect(w.find('[data-test="age"]').text()).toBe('17+')
    expect(w.text()).toContain('Muatan dewasa yang cukup signifikan.')
  })

  it('menampilkan persen konten dewasa dan bobot cerita dengan koma desimal', async () => {
    const w = await open()
    expect(w.find('[data-test="adult"]').text()).toBe('6,4%')
    expect(w.find('[data-test="heaviness"]').text()).toBe('42,5')
  })

  it('bobot cerita yang tidak ada ditampilkan sebagai tanda strip', async () => {
    serve({ whole: WHOLE({ heaviness: null }) })
    expect((await open()).find('[data-test="heaviness"]').text()).toBe('-')
  })

  it('menampilkan tiga batang dimensi dengan persen dan jumlah paragraf', async () => {
    const w = await open()
    const bars = w.findAll('[data-test="dimension-bar"]')
    expect(bars.map((b) => b.attributes('style'))).toEqual(['width: 4.2%;', 'width: 1%;', 'width: 12.5%;'])
    expect(w.text()).toContain('38 paragraf')
    expect(w.text()).toContain('12,5%')
  })

  it('batang tidak pernah melebihi seratus persen', async () => {
    serve({ whole: WHOLE({ dimensions: [{ key: 'violence', label: 'Kekerasan', percent: 140, paragraphs: 5, threshold: 0.8 }] }) })
    expect((await open()).find('[data-test="dimension-bar"]').attributes('style')).toBe('width: 100%;')
  })

  it('menampilkan alasan rating dan catatan bahasa kasar', async () => {
    const w = await open()
    expect(w.findAll('[data-test="reason"]').map((r) => r.text())).toEqual(['Konten seksual 1,0% paragraf (9 paragraf) mencapai batas Mature: minimal 1% dan 2 paragraf.'])
    expect(w.text()).toContain('tidak dihitung dalam rating')
  })

  it('menampilkan tabel hasil tiap bagian berurutan dengan nomor dan rating masing-masing', async () => {
    const rows = (await open()).findAll('[data-test="part"]')
    expect(rows).toHaveLength(3)
    expect(rows[0].text()).toContain('1')
    expect(rows[0].text()).toContain('Bulan Bagian Satu')
    expect(rows[0].find('[data-test="badge"]').text()).toBe('Teen')
    expect(rows[2].find('[data-test="badge"]').text()).toBe('General')
    expect(rows[1].text()).toContain('5,5%')
  })

  it('judul bagian menaut ke halaman hasil bagian itu', async () => {
    const w = await mount(BukuUtuhPage, { props: { id: '4' }, global: { stubs: { Icon: true, RatingBadge: true, TierLock: true, RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } } } })
    await flushPromises()
    const links = w.findAll('[data-test="part"] a').map((a) => JSON.parse(a.attributes('data-to')))
    expect(links).toEqual([
      { name: 'document', params: { id: 11 } },
      { name: 'document', params: { id: 12 } },
      { name: 'document', params: { id: 13 } },
    ])
  })

  it('menjelaskan bahwa yang digabung adalah hasil, bukan berkas', async () => {
    expect((await open()).text()).toContain('Hasil dihitung dari seluruh paragraf semua bagian; berkas asli tidak digabung.')
  })

  it('tabel bisa digulir ke samping di layar kecil', async () => {
    const wrapper = await open()
    expect(wrapper.find('table').element.parentElement.className).toContain('overflow-x-auto')
  })
})

describe('keadaan lain', () => {
  it('menampilkan memuat selama menunggu jawaban', async () => {
    get.mockReturnValue(new Promise(() => {}))
    const w = mount(BukuUtuhPage, { props: { id: '4' }, global: { stubs: { Icon: true, RouterLink: true, RatingBadge: true, TierLock: true } } })
    await flushPromises()
    expect(w.text()).toContain('Memuat')
  })

  it('pengguna non-High melihat kartu terkunci dan endpoint tidak dipanggil', async () => {
    tier.allowed = false
    const w = await open()
    expect(get).not.toHaveBeenCalled()
    expect(w.find('[data-test="lock"]').text()).toBe('high Buku Utuh khusus High Tier')
    expect(w.find('h1').exists()).toBe(false)
  })

  it('seri yang tidak ditemukan menampilkan pesan dan tombol ke koleksi', async () => {
    serve({ wholeError: fail(404, 'Koleksi tidak ditemukan.') })
    const w = await open()
    expect(w.find('[data-test="missing"]').text()).toContain('Seri tidak ditemukan')
    expect(w.find('[data-test="missing"]').text()).toContain('Ke koleksi')
  })

  it('bagian yang belum selesai menampilkan pesan server tanpa hasil', async () => {
    const message = 'Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: Bagian Dua.'
    serve({ wholeError: fail(409, message) })
    const w = await open()
    expect(w.find('[data-test="not-ready"]').text()).toContain(message)
    expect(w.find('[data-test="dimension-bar"]').exists()).toBe(false)
    expect(w.find('h1').exists()).toBe(false)
  })

  it('galat lain menampilkan pesan dan tombol coba lagi yang mengulang pemanggilan', async () => {
    get.mockRejectedValueOnce(new Error('mati'))
    const w = await open()
    expect(w.find('[data-test="error"]').text()).toContain('Gagal menyusun Buku Utuh.')
    await w.find('[data-test="error"] button').trigger('click')
    await flushPromises()
    expect(wholeCalls()).toHaveLength(2)
    expect(w.find('h1').text()).toBe('Trilogi Bulan')
  })

  it('galat dengan pesan dari server memakai pesan itu', async () => {
    serve({ wholeError: fail(500, 'Galat dari server.') })
    expect((await open()).find('[data-test="error"]').text()).toContain('Galat dari server.')
  })
})

describe('halaman hasil tidak lagi memuat bagian rangkuman, tokoh, atau baca', () => {
  it('hanya memanggil endpoint hasil gabungan', async () => {
    const w = await open()
    expect(get).toHaveBeenCalledTimes(1)
    expect(w.find('[data-test="summary-section"]').exists()).toBe(false)
    expect(w.find('[data-test="characters-section"]').exists()).toBe(false)
  })
})
