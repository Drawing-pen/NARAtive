import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { ref } from 'vue'

const get = vi.fn()
let state

vi.mock('@/lib/api', () => ({ default: { get: (...args) => get(...args) } }))
vi.mock('@/lib/auth', () => ({ hasTier: () => true }))
vi.mock('@/lib/characters', () => ({ useCharacters: () => state }))

import RelasiPage from '@/pages/RelasiPage.vue'
import TokohPage from '@/pages/TokohPage.vue'

const PEOPLE = [
  { id: 1, name: 'Raib', mention_count: 30, aliases: 'Putri', biodata: 'Tokoh utama.', has_photo: true },
  { id: 2, name: 'Seli', mention_count: 20, aliases: null, biodata: 'Sahabat.', has_photo: false },
]

function setup(extra = {}, data = { status: 'done', progress: null, characters: PEOPLE, relations: [{ a: 1, b: 2, type: 'sahabat', weight: 3, chapter: 2 }] }) {
  state = {
    doc: ref({ title: 'Trilogi Bulan', status: 'done' }),
    data: ref(data),
    loading: ref(false),
    missing: ref(false),
    error: ref(''),
    locked: ref(false),
    starting: ref(false),
    seriesNotReady: ref(''),
    start: vi.fn(),
    ...extra,
  }
}

const link = { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' }

function open(Page, props = { id: '4', series: true }) {
  return mount(Page, {
    props,
    global: { stubs: { Icon: true, RouterLink: link, AuthImage: { props: ['path'], template: '<span :data-path="path"><slot /></span>' }, PictureControls: true, TierLock: true } },
  })
}

beforeEach(() => {
  get.mockReset()
  get.mockResolvedValue({ data: [{ number: 1, title: 'Satu' }, { number: 2, title: 'Dua' }, { number: 3, title: 'Tiga' }] })
  setup()
})

describe('TokohPage pada mode seri', () => {
  it('memakai nama seri sebagai judul dan label tokoh gabungan', async () => {
    const w = open(TokohPage)
    expect(w.find('h1').text()).toBe('Trilogi Bulan')
    expect(w.text()).toContain('Tokoh gabungan')
  })

  it('foto diambil lewat endpoint seri', () => {
    const w = open(TokohPage)
    expect(w.find('[data-path]').attributes('data-path')).toBe('/collections/4/whole/characters/1/photo')
  })

  it('tidak menampilkan tombol deteksi ulang atau pengatur foto', () => {
    const w = open(TokohPage)
    expect(w.text()).not.toContain('Deteksi ulang')
    expect(w.findComponent({ name: 'PictureControls' }).exists()).toBe(false)
  })

  it('tautan relasi menuju relasi gabungan', () => {
    const w = open(TokohPage)
    const targets = w.findAll('a').map((a) => JSON.parse(a.attributes('data-to')))
    expect(targets).toContainEqual({ name: 'whole-relations', params: { id: '4' } })
  })

  it('belum siap: menampilkan pesan server dan tautan kembali ke Buku Utuh', () => {
    setup({ seriesNotReady: ref('Deteksi tokoh tiap bagian dulu. Belum ada tokoh: B.') }, null)
    const w = open(TokohPage)
    const box = w.find('[data-test="series-not-ready"]')
    expect(box.text()).toContain('Deteksi tokoh tiap bagian dulu. Belum ada tokoh: B.')
    expect(JSON.parse(box.find('a').attributes('data-to'))).toEqual({ name: 'whole', params: { id: '4' } })
    expect(w.text()).not.toContain('Deteksi tokoh cerita')
  })

  it('mode buku biasa tetap memakai endpoint dokumen dan tombol deteksi ulang', () => {
    const w = open(TokohPage, { id: '1' })
    expect(w.find('[data-path]').attributes('data-path')).toBe('/documents/1/characters/1/photo')
    expect(w.text()).toContain('Deteksi ulang')
    expect(w.text()).toContain('Deskripsi tokoh')
  })
})

describe('RelasiPage pada mode seri', () => {
  it('memuat daftar bab gabungan dari endpoint seri', async () => {
    open(RelasiPage)
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/collections/4/whole/chapters')
  })

  it('memuat foto tokoh lewat endpoint seri', async () => {
    get.mockImplementation(async (url) => (url.endsWith('/photo') ? { data: new Blob(['x']) } : { data: [] }))
    globalThis.URL.createObjectURL = vi.fn(() => 'blob:uji')
    open(RelasiPage)
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/collections/4/whole/characters/1/photo', { responseType: 'blob' })
  })

  it('judul, label, dan tautan tokoh mengikuti mode seri', async () => {
    const w = open(RelasiPage)
    await flushPromises()
    expect(w.find('h1').text()).toBe('Trilogi Bulan')
    expect(w.text()).toContain('Relasi gabungan')
    const targets = w.findAll('a').map((a) => JSON.parse(a.attributes('data-to')))
    expect(targets).toContainEqual({ name: 'whole-characters', params: { id: '4' } })
  })

  it('belum siap: pesan server dan tautan kembali', async () => {
    setup({ seriesNotReady: ref('Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: B.') }, null)
    const w = open(RelasiPage)
    await flushPromises()
    expect(w.find('[data-test="series-not-ready"]').text()).toContain('Belum selesai: B.')
  })

  it('mode buku biasa memakai endpoint dokumen', async () => {
    open(RelasiPage, { id: '1' })
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/documents/1/chapters')
  })
})

describe('TokohPage pada mode seri: penyatuan dengan AI', () => {
  const MERGE = (o = {}) => ({ status: null, at: null, merged: 0, applied: false, outdated: false, ready: true, available: true, ...o })
  const startMerge = vi.fn()

  function withMerge(merge, extra = {}) {
    setup({ merge: ref(merge), mergeError: ref(''), mergeStarting: ref(false), startMerge, ...extra })
    return open(TokohPage)
  }

  beforeEach(() => startMerge.mockReset())

  it('belum pernah dijalankan: tombol Satukan dengan AI aktif', () => {
    const w = withMerge(MERGE())
    expect(w.find('[data-test="merge-create"]').text()).toBe('Satukan dengan AI')
    expect(w.find('[data-test="merge-create"]').attributes('disabled')).toBeUndefined()
  })

  it('menekan tombol memanggil startMerge', async () => {
    const w = withMerge(MERGE())
    await w.find('[data-test="merge-create"]').trigger('click')
    expect(startMerge).toHaveBeenCalledTimes(1)
  })

  it('belum siap: pesan dan tombol terkunci', () => {
    const w = withMerge(MERGE({ ready: false }))
    expect(w.find('[data-test="merge-unready"]').exists()).toBe(true)
    expect(w.find('[data-test="merge-create"]').attributes('disabled')).toBeDefined()
  })

  it('AI tidak tersedia: pesan dan tombol terkunci', () => {
    const w = withMerge(MERGE({ available: false }))
    expect(w.find('[data-test="merge-unavailable"]').exists()).toBe(true)
    expect(w.find('[data-test="merge-create"]').attributes('disabled')).toBeDefined()
  })

  it('berjalan: penunjuk tampil dan tombol terkunci', () => {
    const w = withMerge(MERGE({ status: 'running' }))
    expect(w.find('[data-test="merge-running"]').text()).toContain('AI sedang memeriksa tokoh')
    expect(w.find('[data-test="merge-create"]').attributes('disabled')).toBeDefined()
  })

  it('selesai: jumlah kelompok, waktu, dan tombol Jalankan ulang', () => {
    const w = withMerge(MERGE({ status: 'done', applied: true, merged: 2, at: '2026-11-27T09:00:00' }))
    expect(w.find('[data-test="merge-done"]').text()).toContain('2 kelompok tokoh disatukan oleh AI')
    expect(w.find('[data-test="merge-create"]').text()).toBe('Jalankan ulang')
    expect(w.find('[data-test="merge-outdated"]').exists()).toBe(false)
  })

  it('usang: catatan tampil dan tombol Jalankan ulang', () => {
    const w = withMerge(MERGE({ status: 'done', outdated: true, merged: 1, at: '2026-11-27T09:00:00' }))
    expect(w.find('[data-test="merge-outdated"]').text()).toBe('Tokoh seri berubah sejak hasil ini dibuat. Jalankan ulang agar sesuai.')
    expect(w.find('[data-test="merge-done"]').exists()).toBe(false)
    expect(w.find('[data-test="merge-create"]').text()).toBe('Jalankan ulang')
  })

  it('gagal: pesan ramah dan tombol Coba lagi', () => {
    const w = withMerge(MERGE({ status: 'failed' }))
    expect(w.find('[data-test="merge-failed"]').text()).toContain('Penyatuan dengan AI gagal')
    expect(w.find('[data-test="merge-create"]').text()).toBe('Coba lagi')
  })

  it('galat dari server ditampilkan', () => {
    const w = withMerge(MERGE(), { mergeError: ref('Penggabungan lewat AI butuh layanan AI (9router atau Gemini) di server.') })
    expect(w.find('[data-test="merge-error"]').text()).toContain('butuh layanan AI')
  })

  it('tombol terkunci saat permintaan sedang dikirim', () => {
    const w = withMerge(MERGE(), { mergeStarting: ref(true) })
    expect(w.find('[data-test="merge-create"]').attributes('disabled')).toBeDefined()
  })

  it('tanpa status penyatuan kartu tidak tampil', () => {
    const w = withMerge(null)
    expect(w.find('[data-test="merge-card"]').exists()).toBe(false)
  })

  it('mode buku biasa tidak menampilkan kartu walau ada status', () => {
    setup({ merge: ref(MERGE()) })
    const w = open(TokohPage, { id: '1' })
    expect(w.find('[data-test="merge-card"]').exists()).toBe(false)
  })
})
