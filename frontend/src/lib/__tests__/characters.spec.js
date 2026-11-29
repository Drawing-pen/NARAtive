import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'

const get = vi.fn()
const post = vi.fn()

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), post: (...args) => post(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))

import { useCharacters } from '@/lib/characters'

const fail = (status, detail) => Object.assign(new Error('gagal'), { response: { status, data: { detail } } })

function run(series) {
  let api
  const Probe = defineComponent({
    setup() {
      api = useCharacters(() => '4', () => series)
      return () => h('div')
    },
  })
  mount(Probe)
  return () => api
}

beforeEach(() => {
  get.mockReset()
  post.mockReset()
})

describe('useCharacters mode buku', () => {
  it('memuat buku dan tokohnya', async () => {
    get.mockImplementation(async (url) => (url === '/documents/4' ? { data: { title: 'Buku' } } : { data: { status: 'done', characters: [] } }))
    const state = run(false)
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/documents/4/characters')
    expect(state().doc.value.title).toBe('Buku')
  })
})

describe('useCharacters mode seri', () => {
  it('memuat tokoh gabungan dan memakai nama seri sebagai judul', async () => {
    get.mockImplementation(async (url) =>
      url.endsWith('/whole/characters') ? { data: { status: 'done', characters: [{ id: 1 }], relations: [] } } : { data: { name: 'Trilogi Bulan' } },
    )
    const state = run(true)
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/collections/4/whole/characters')
    expect(get).not.toHaveBeenCalledWith('/documents/4')
    expect(state().doc.value).toEqual({ title: 'Trilogi Bulan', status: 'done' })
    expect(state().data.value.characters).toHaveLength(1)
    expect(state().seriesNotReady.value).toBe('')
  })

  it('409 menyimpan pesan server tanpa dianggap galat', async () => {
    get.mockRejectedValue(fail(409, 'Deteksi tokoh tiap bagian dulu. Belum ada tokoh: B.'))
    const state = run(true)
    await flushPromises()
    expect(state().seriesNotReady.value).toBe('Deteksi tokoh tiap bagian dulu. Belum ada tokoh: B.')
    expect(state().error.value).toBe('')
    expect(state().doc.value.title).toBe('Buku Utuh')
  })

  it('404 menandai seri tidak ditemukan', async () => {
    get.mockRejectedValue(fail(404, 'Koleksi tidak ditemukan.'))
    const state = run(true)
    await flushPromises()
    expect(state().missing.value).toBe(true)
  })

  it('403 mengunci halaman tanpa meminta dokumen', async () => {
    get.mockRejectedValue(fail(403, 'Fitur ini khusus pengguna High Tier.'))
    const state = run(true)
    await flushPromises()
    expect(state().locked.value).toBe(true)
    expect(get).not.toHaveBeenCalledWith('/documents/4')
  })

  it('galat lain menampilkan pesan umum', async () => {
    get.mockRejectedValue(new Error('mati'))
    const state = run(true)
    await flushPromises()
    expect(state().error.value).toBe('Gagal mengambil data tokoh.')
  })

  it('start tidak mengirim apa pun pada mode seri', async () => {
    get.mockResolvedValue({ data: { name: 'S', status: 'done', characters: [], relations: [] } })
    const state = run(true)
    await flushPromises()
    await state().start()
    expect(post).not.toHaveBeenCalled()
  })
})

describe('useCharacters penyatuan AI pada mode seri', () => {
  const MERGE = (o = {}) => ({ status: null, at: null, merged: 0, applied: false, outdated: false, ready: true, available: true, ...o })

  function serve({ merge = MERGE(), mergeError = null } = {}) {
    get.mockImplementation(async (url) => {
      if (url.endsWith('/whole/characters/merge')) {
        if (mergeError) throw mergeError
        return { data: merge }
      }
      if (url.endsWith('/whole/characters')) return { data: { status: 'done', characters: [{ id: 1 }], relations: [] } }
      return { data: { name: 'Trilogi Bulan' } }
    })
  }

  it('memuat status penyatuan setelah tokoh gabungan dimuat', async () => {
    serve({ merge: MERGE({ applied: true, merged: 2 }) })
    const state = run(true)
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/collections/4/whole/characters/merge')
    expect(state().merge.value.merged).toBe(2)
  })

  it('mode buku biasa tidak memuat status penyatuan', async () => {
    get.mockImplementation(async (url) => (url === '/documents/4' ? { data: { title: 'Buku' } } : { data: { status: 'done', characters: [] } }))
    const state = run(false)
    await flushPromises()
    expect(get).not.toHaveBeenCalledWith('/collections/4/whole/characters/merge')
    expect(state().merge.value).toBe(null)
  })

  it('status yang gagal dimuat dibiarkan kosong tanpa mengganggu tokoh', async () => {
    serve({ mergeError: new Error('mati') })
    const state = run(true)
    await flushPromises()
    expect(state().merge.value).toBe(null)
    expect(state().data.value.characters).toHaveLength(1)
  })

  it('startMerge mengirim permintaan dan menyimpan status berjalan', async () => {
    serve()
    post.mockResolvedValue({ data: MERGE({ status: 'running' }) })
    const state = run(true)
    await flushPromises()
    await state().startMerge()
    expect(post).toHaveBeenCalledWith('/collections/4/whole/characters/merge')
    expect(state().merge.value.status).toBe('running')
    expect(state().mergeError.value).toBe('')
  })

  it('galat dari server saat memulai ditampilkan apa adanya', async () => {
    serve()
    post.mockRejectedValue(fail(503, 'Penggabungan lewat AI butuh layanan AI (9router atau Gemini) di server.'))
    const state = run(true)
    await flushPromises()
    await state().startMerge()
    expect(state().mergeError.value).toBe('Penggabungan lewat AI butuh layanan AI (9router atau Gemini) di server.')
  })

  it('galat tanpa pesan memakai pesan umum', async () => {
    serve()
    post.mockRejectedValue(new Error('mati'))
    const state = run(true)
    await flushPromises()
    await state().startMerge()
    expect(state().mergeError.value).toBe('Gagal memulai penyatuan tokoh dengan AI.')
  })

  it('selama berjalan memeriksa tiap tiga detik dan memuat ulang tokoh saat selesai', async () => {
    vi.useFakeTimers()
    try {
      serve({ merge: MERGE({ status: 'running' }) })
      const state = run(true)
      await flushPromises()
      get.mockClear()
      serve({ merge: MERGE({ status: 'done', applied: true, merged: 1 }) })
      await vi.advanceTimersByTimeAsync(3000)
      await flushPromises()
      expect(get).toHaveBeenCalledWith('/collections/4/whole/characters/merge')
      expect(get).toHaveBeenCalledWith('/collections/4/whole/characters')
      expect(state().merge.value.status).toBe('done')
      get.mockClear()
      await vi.advanceTimersByTimeAsync(9000)
      expect(get).not.toHaveBeenCalled()
    } finally {
      vi.useRealTimers()
    }
  })
})
