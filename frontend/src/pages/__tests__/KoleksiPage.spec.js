import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
const put = vi.fn()

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), post: (...args) => post(...args), put: (...args) => put(...args), delete: vi.fn() },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))
vi.mock('@/lib/auth', () => ({ tierKey: () => 'free' }))

import KoleksiPage from '@/pages/KoleksiPage.vue'
import { network } from '@/lib/network'

const DOCS = [
  { id: 1, title: 'Bulan Satu', status: 'done' },
  { id: 2, title: 'Bulan Dua', status: 'done' },
  { id: 3, title: 'Resep Kue', status: 'done' },
]
const USAGE = (o = {}) => ({ used: 3, monthly_limit: 15, extra_checks: 0, active_books: 3, max_active: 50, max_pages: 300, resets_at: '2026-12-01T00:00:00', ...o })
const fail = (status, detail) => Object.assign(new Error('x'), { response: { status, data: { detail } } })

let usage

function serve({ docs = DOCS, collections = [], overviewError = null } = {}) {
  get.mockImplementation(async (url) => {
    if (url === '/documents') return { data: docs }
    if (url === '/collections') return { data: collections }
    if (url === '/billing/overview') {
      if (overviewError) throw overviewError
      return { data: { usage } }
    }
    throw new Error(`url tak terduga: ${url}`)
  })
}

const stubs = {
  Icon: true,
  RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' },
  BookCard: true,
  SeriesCard: true,
  SeriesViewer: true,
  TierChip: true,
  SeriesDialog: { props: ['flags', 'saving', 'preselected'], emits: ['save', 'clear-flags', 'close', 'dissolve'], template: '<div data-test="dialog" :data-flags="JSON.stringify(flags)" :data-saving="String(saving)" />' },
}

async function open() {
  const w = mount(KoleksiPage, { global: { stubs } })
  await flushPromises()
  return w
}

function pick(w, files) {
  const input = w.find('input[type="file"]')
  Object.defineProperty(input.element, 'files', { value: files, configurable: true })
  return input.trigger('change')
}

const pdf = (name = 'Buku.pdf') => new File(['x'], name, { type: 'application/pdf' })
const epub = (name = 'Buku.epub') => new File(['x'], name, { type: 'application/epub+zip' })

beforeEach(() => {
  get.mockReset()
  post.mockReset()
  put.mockReset()
  usage = USAGE()
  serve()
})

describe('kuota analisis bulan ini', () => {
  const card = (w) => w.find('[data-test="quota-card"]')

  it('menampilkan sisa dan batas dengan batang terpakai', async () => {
    const w = await open()
    expect(card(w).attributes('data-state')).toBe('ok')
    expect(w.find('[data-test="quota-remaining"]').text()).toBe('Sisa 12')
    expect(w.find('[data-test="quota-breakdown"]').text()).toBe('12 dari paket')
    expect(card(w).text()).toContain('Terpakai 3 dari 15')
    expect(card(w).find('[role="progressbar"] > div').attributes('style')).toContain('width: 20%')
    expect(card(w).text()).toContain('Direset')
  })

  it('sisa satu diberi tanda kuning dan ajakan paket', async () => {
    usage = USAGE({ used: 14 })
    const w = await open()
    expect(card(w).attributes('data-state')).toBe('low')
    expect(w.find('[data-test="quota-low"]').text()).toBe('Tinggal satu analisis lagi.')
    expect(card(w).find('a').exists()).toBe(true)
  })

  it('habis diberi warna merah mencolok, tulisan tebal, dan ajakan paket', async () => {
    usage = USAGE({ used: 15 })
    const w = await open()
    expect(card(w).attributes('data-state')).toBe('out')
    expect(card(w).classes().join(' ')).toContain('!border-danger')
    expect(w.find('[data-test="quota-remaining"]').text()).toContain('Sisa 0')
    expect(w.find('[data-test="quota-remaining"]').classes()).toContain('text-danger')
    expect(w.find('[data-test="quota-out"]').text()).toContain('Kuota bulan ini habis')
    expect(JSON.parse(card(w).find('a').attributes('data-to'))).toEqual({ name: 'plans' })
  })

  it('pemakaian melebihi batas tetap terbaca sisa nol', async () => {
    usage = USAGE({ used: 20 })
    const w = await open()
    expect(w.find('[data-test="quota-remaining"]').text()).toContain('Sisa 0')
    expect(card(w).find('[role="progressbar"] > div').attributes('style')).toContain('width: 100%')
  })

  it('High tanpa batas', async () => {
    usage = USAGE({ monthly_limit: null, used: 40 })
    const w = await open()
    expect(card(w).attributes('data-state')).toBe('unlimited')
    expect(w.find('[data-test="quota-remaining"]').text()).toBe('Tanpa batas')
    expect(card(w).find('[role="progressbar"]').exists()).toBe(false)
  })

  it('analisis tambahan digabung ke sisa dan dirinci di bawahnya', async () => {
    usage = USAGE({ extra_checks: 4 })
    const w = await open()
    expect(w.find('[data-test="quota-remaining"]').text()).toBe('Sisa 16')
    expect(w.find('[data-test="quota-breakdown"]').text()).toBe('12 dari paket + 4 analisis tambahan')
    expect(w.find('[data-test="quota-extra"]').exists()).toBe(false)
  })

  it('tanpa analisis tambahan rincian hanya menyebut sisa dari paket', async () => {
    expect((await open()).find('[data-test="quota-breakdown"]').text()).not.toContain('tambahan')
  })

  it('paket habis tetapi masih ada analisis tambahan: belum dianggap habis', async () => {
    usage = USAGE({ used: 15, extra_checks: 3 })
    const w = await open()
    expect(card(w).attributes('data-state')).toBe('ok')
    expect(w.find('[data-test="quota-remaining"]').text()).toBe('Sisa 3')
    expect(w.find('[data-test="quota-breakdown"]').text()).toBe('0 dari paket + 3 analisis tambahan')
    expect(w.find('[data-test="quota-out"]').exists()).toBe(false)
  })

  it('paket habis dan tinggal satu analisis tambahan: peringatan kuning', async () => {
    usage = USAGE({ used: 15, extra_checks: 1 })
    expect(card(await open()).attributes('data-state')).toBe('low')
  })

  it('paket dan analisis tambahan sama-sama habis: merah', async () => {
    usage = USAGE({ used: 15, extra_checks: 0 })
    expect(card(await open()).attributes('data-state')).toBe('out')
  })

  it('tanpa data pemakaian kartu tidak tampil dan halaman tetap jalan', async () => {
    serve({ overviewError: new Error('mati') })
    const w = await open()
    expect(card(w).exists()).toBe(false)
    expect(w.text()).toContain('Koleksi e-book')
  })

  it('dimuat ulang setelah unggahan agar sisa kuota ikut turun', async () => {
    post.mockResolvedValue({ data: { id: 9 } })
    const w = await open()
    usage = USAGE({ used: 4 })
    await pick(w, [epub()])
    await flushPromises()
    expect(w.find('[data-test="quota-remaining"]').text()).toBe('Sisa 11')
  })
})

describe('keterangan bahasa', () => {
  it('kartu unggah menyebut Indonesia dan Inggris', async () => {
    expect((await open()).find('[data-test="language-note"]').text()).toContain('Indonesia dan Inggris')
  })
})

describe('pemeriksaan sebelum mengunggah PDF', () => {
  const OK = { kind: 'pdf', page_count: 10, ocr_pages: 0, estimated_minutes: 0, level: 'ok', message: '' }
  const CONFIRM = { kind: 'pdf', page_count: 80, ocr_pages: 60, estimated_minutes: 2, level: 'confirm', message: 'Naskah ini punya 60 halaman yang harus dibaca khusus oleh sistem, sekitar 2 menit. Lanjutkan?' }
  const SPLIT = { kind: 'pdf', page_count: 200, ocr_pages: 150, estimated_minutes: 5, level: 'split', message: 'Disarankan memecahnya di bawah 100 halaman lalu mengelompokkannya sebagai seri.' }

  function route(check) {
    post.mockImplementation(async (url) => {
      if (url === '/documents/check') {
        if (check instanceof Error) throw check
        return { data: check }
      }
      return { data: { id: 9 } }
    })
  }

  const uploads = () => post.mock.calls.filter(([url]) => url === '/documents')
  const checks = () => post.mock.calls.filter(([url]) => url === '/documents/check')

  it('PDF biasa diperiksa lalu langsung diunggah tanpa dialog', async () => {
    route(OK)
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    expect(checks()).toHaveLength(1)
    expect(uploads()).toHaveLength(1)
    expect(w.find('[data-test="ocr-dialog"]').exists()).toBe(false)
  })

  it('EPUB tidak diperiksa', async () => {
    route(OK)
    const w = await open()
    await pick(w, [epub()])
    await flushPromises()
    expect(checks()).toHaveLength(0)
    expect(uploads()).toHaveLength(1)
  })

  it('50 halaman ke atas menampilkan dialog dengan pesan server dan menahan unggahan', async () => {
    route(CONFIRM)
    const w = await open()
    await pick(w, [pdf('Scan.pdf')])
    await flushPromises()
    const dialog = w.find('[data-test="ocr-dialog"]')
    expect(dialog.attributes('data-level')).toBe('confirm')
    expect(dialog.text()).toContain('Scan.pdf')
    expect(w.find('[data-test="ocr-message"]').text()).toBe(CONFIRM.message)
    expect(dialog.text()).toContain('Naskah ini butuh waktu lebih lama')
    expect(uploads()).toHaveLength(0)
  })

  it('Lanjutkan mengunggah berkas itu', async () => {
    route(CONFIRM)
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    await w.find('[data-test="ocr-continue"]').trigger('click')
    await flushPromises()
    expect(uploads()).toHaveLength(1)
    expect(w.find('[data-test="ocr-dialog"]').exists()).toBe(false)
  })

  it('Batal tidak mengunggah dan tidak menampilkan galat', async () => {
    route(CONFIRM)
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    await w.find('[data-test="ocr-cancel"]').trigger('click')
    await flushPromises()
    expect(uploads()).toHaveLength(0)
    expect(w.find('[role="alert"]').exists()).toBe(false)
    expect(w.find('[data-test="ocr-dialog"]').exists()).toBe(false)
  })

  it('100 halaman ke atas memakai peringatan memecah naskah', async () => {
    route(SPLIT)
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    expect(w.find('[data-test="ocr-dialog"]').attributes('data-level')).toBe('split')
    expect(w.find('[data-test="ocr-dialog"]').text()).toContain('sebaiknya dipecah')
    expect(w.find('[data-test="ocr-message"]').text()).toContain('seri')
  })

  it('dialog tidak memakai kata OCR, scan, atau gambar', async () => {
    route(CONFIRM)
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    const text = w.find('[data-test="ocr-dialog"]').text().toLowerCase()
    expect(['ocr', 'scan', 'gambar'].some((word) => text.includes(word))).toBe(false)
  })

  it('melebihi batas halaman: pesan server tampil dan berkas tidak diunggah', async () => {
    route(fail(400, 'Berkas ini punya 600 halaman yang harus dibaca khusus, melebihi batas 500 halaman per berkas.'))
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('melebihi batas 500 halaman')
    expect(uploads()).toHaveLength(0)
  })

  it('berkas terlalu besar: pesan server tampil dan berkas tidak diunggah', async () => {
    route(fail(413, 'Berkas terlalu besar: maksimal 10 MB.'))
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('maksimal 10 MB')
    expect(uploads()).toHaveLength(0)
  })

  it('pemeriksaan yang gagal karena jaringan tidak menghalangi unggahan', async () => {
    route(fail(500, 'galat'))
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    expect(uploads()).toHaveLength(1)
  })

  it('beberapa berkas: tiap berkas bermasalah ditanya sendiri dan yang batal dilewati', async () => {
    post.mockImplementation(async (url, body) => {
      if (url === '/documents/check') return { data: body.get('file').name === 'Besar.pdf' ? CONFIRM : OK }
      return { data: { id: 9 } }
    })
    const w = await open()
    await pick(w, [pdf('Kecil.pdf'), pdf('Besar.pdf'), epub('Novel.epub')])
    await flushPromises()
    expect(uploads()).toHaveLength(1)
    await w.find('[data-test="ocr-cancel"]').trigger('click')
    await flushPromises()
    expect(uploads().map(([, body]) => body.get('file').name)).toEqual(['Kecil.pdf', 'Novel.epub'])
  })

  it('format yang salah tetap ditolak tanpa memanggil server', async () => {
    route(OK)
    const w = await open()
    await pick(w, [new File(['x'], 'catatan.txt', { type: 'text/plain' })])
    await flushPromises()
    expect(post).not.toHaveBeenCalled()
    expect(w.find('[role="alert"]').text()).toContain('Format file tidak didukung')
  })
})

describe('menyimpan seri dengan pemeriksaan relevansi', () => {
  async function dialog() {
    const w = await open()
    await w.findAll('button').find((b) => b.text().includes('Buat seri dari beberapa e-book')).trigger('click')
    return w
  }
  const emitSave = (w, payload) => w.findComponent('[data-test="dialog"]').vm.$emit('save', payload)

  it('memeriksa dengan buku pertama sebagai acuan sebelum menyimpan', async () => {
    post.mockImplementation(async (url) => (url === '/collections/relevance' ? { data: { checked: true, flagged: [] } } : { data: { id: 5 } }))
    const w = await dialog()
    emitSave(w, { name: 'Trilogi', ids: [2, 1, 3] })
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/collections/relevance', { document_ids: [2, 1, 3], anchor_id: 2 })
    expect(post).toHaveBeenCalledWith('/collections', { name: 'Trilogi', document_ids: [2, 1, 3] })
  })

  it('buku yang ditandai tidak langsung disimpan: dialog menerima peringatan', async () => {
    const flagged = [{ id: 3, title: 'Resep Kue', reason: 'Tidak berhubungan.' }]
    post.mockResolvedValue({ data: { checked: true, flagged } })
    const w = await dialog()
    emitSave(w, { name: 'Trilogi', ids: [1, 2, 3] })
    await flushPromises()
    expect(JSON.parse(w.find('[data-test="dialog"]').attributes('data-flags'))).toEqual(flagged)
    expect(post).not.toHaveBeenCalledWith('/collections', expect.anything())
    expect(w.find('[data-test="dialog"]').attributes('data-saving')).toBe('false')
  })

  it('Tetap simpan melewati pemeriksaan dan menyimpan', async () => {
    post.mockImplementation(async (url) => ({ data: url === '/collections/relevance' ? { checked: true, flagged: [{ id: 3, title: 'X', reason: 'Y' }] } : { id: 5 } }))
    const w = await dialog()
    emitSave(w, { name: 'Trilogi', ids: [1, 2, 3] })
    await flushPromises()
    post.mockClear()
    emitSave(w, { name: 'Trilogi', ids: [1, 2, 3], force: true })
    await flushPromises()
    expect(post.mock.calls.map(([url]) => url)).toEqual(['/collections'])
  })

  it('peringatan dibersihkan saat dialog meminta', async () => {
    post.mockResolvedValue({ data: { checked: true, flagged: [{ id: 3, title: 'X', reason: 'Y' }] } })
    const w = await dialog()
    emitSave(w, { name: 'Trilogi', ids: [1, 2, 3] })
    await flushPromises()
    w.findComponent('[data-test="dialog"]').vm.$emit('clear-flags')
    await flushPromises()
    expect(JSON.parse(w.find('[data-test="dialog"]').attributes('data-flags'))).toEqual([])
  })

  it('pemeriksaan yang gagal tidak menghalangi penyimpanan', async () => {
    post.mockImplementation(async (url) => {
      if (url === '/collections/relevance') throw fail(500, 'galat')
      return { data: { id: 5 } }
    })
    const w = await dialog()
    emitSave(w, { name: 'Trilogi', ids: [1, 2] })
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/collections', { name: 'Trilogi', document_ids: [1, 2] })
  })

  it('pemeriksaan yang tidak bisa dilakukan menyimpan seperti biasa', async () => {
    post.mockImplementation(async (url) => ({ data: url === '/collections/relevance' ? { checked: false, flagged: [] } : { id: 5 } }))
    const w = await dialog()
    emitSave(w, { name: 'Trilogi', ids: [1, 2] })
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/collections', { name: 'Trilogi', document_ids: [1, 2] })
  })
})

describe('galat unggahan per berkas per baris', () => {
  it('beberapa berkas yang gagal tampil sebagai daftar, satu baris per berkas', async () => {
    post.mockImplementation(async (url, body) => {
      if (url === '/documents/check') return { data: { level: 'ok' } }
      throw fail(400, `Berkas tidak dapat dibuka: ${body.get('file').name}.`)
    })
    const w = await open()
    await pick(w, [pdf('Satu.pdf'), epub('Dua.epub'), new File(['x'], 'catatan.txt', { type: 'text/plain' })])
    await flushPromises()
    const lines = w.findAll('[data-test="upload-error"]').map((li) => li.text())
    expect(lines).toHaveLength(3)
    expect(lines[0]).toContain('Satu.pdf: ')
    expect(lines[1]).toContain('Dua.epub: ')
    expect(lines[2]).toBe('catatan.txt: Format file tidak didukung. Unggah file berformat PDF atau EPUB.')
  })

  it('satu berkas yang gagal tampil tanpa awalan nama berkas', async () => {
    post.mockImplementation(async (url) => {
      if (url === '/documents/check') return { data: { level: 'ok' } }
      throw fail(400, 'Berkas tidak dapat dibuka.')
    })
    const w = await open()
    await pick(w, [pdf()])
    await flushPromises()
    expect(w.findAll('[data-test="upload-error"]').map((li) => li.text())).toEqual(['Berkas tidak dapat dibuka.'])
  })

  it('unggahan berikutnya mengosongkan daftar galat lama', async () => {
    post.mockImplementation(async (url) => (url === '/documents/check' ? { data: { level: 'ok' } } : { data: { id: 1 } }))
    const w = await open()
    await pick(w, [new File(['x'], 'a.txt', { type: 'text/plain' })])
    await flushPromises()
    expect(w.find('[data-test="upload-errors"]').exists()).toBe(true)
    await pick(w, [epub()])
    await flushPromises()
    expect(w.find('[data-test="upload-errors"]').exists()).toBe(false)
  })

  it('tanpa galat daftar tidak tampil', async () => {
    expect((await open()).find('[data-test="upload-errors"]').exists()).toBe(false)
  })
})

describe('pemuatan ulang otomatis saat koneksi terputus', () => {
  const READING = [{ id: 1, title: 'Sedang dibaca', status: 'reading' }]

  afterEach(() => {
    vi.useRealTimers()
    network.online = true
  })

  it('tidak memanggil server saat offline dan melanjutkan setelah koneksi kembali', async () => {
    vi.useFakeTimers()
    serve({ docs: READING })
    const w = mount(KoleksiPage, { global: { stubs } })
    await flushPromises()
    get.mockClear()
    network.online = false
    await vi.advanceTimersByTimeAsync(3000)
    expect(get).not.toHaveBeenCalled()
    network.online = true
    await vi.advanceTimersByTimeAsync(3000)
    expect(get).toHaveBeenCalledWith('/documents')
    w.unmount()
  })

  it('buku yang sudah selesai tidak memicu pemuatan ulang sama sekali', async () => {
    vi.useFakeTimers()
    serve({ docs: [{ id: 1, title: 'Selesai', status: 'done' }] })
    const w = mount(KoleksiPage, { global: { stubs } })
    await flushPromises()
    get.mockClear()
    await vi.advanceTimersByTimeAsync(9000)
    expect(get).not.toHaveBeenCalled()
    w.unmount()
  })
})

