import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), post: (...args) => post(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))

import AdminPage from '@/pages/AdminPage.vue'

function days(key, last) {
  return Array.from({ length: 30 }, (_, i) => ({ date: `2026-10-${String(i + 1).padStart(2, '0')}`, [key]: i === 29 ? last : 0 }))
}

const DATA = {
  users: { total: 42, inactive: 2, per_tier: { free: 30, middle: 8, high: 2 }, signups: days('count', 5) },
  revenue: {
    paid_total: 1_250_000,
    paid_this_month: 350_000,
    by_status: { pending: 1, paid: 9, failed: 2, expired: 3, cancelled: 0 },
    by_plan: { middle: { count: 6, amount: 174_000 }, high: { count: 3, amount: 177_000 }, pay_per_check: { count: 0, amount: 0 } },
    per_day: days('amount', 59_000),
  },
  documents: {
    total: 77,
    by_status: { uploaded: 0, queued: 1, analyzing: 2, done: 70, failed: 4 },
    uploads: days('count', 3),
    failure_reasons: [{ reason: 'PDF terenkripsi', count: 3 }, { reason: 'Teks tidak terbaca', count: 1 }],
    summary: { done: 20, partial: 2, failed: 1 },
    characters: { done: 15, partial: 1, failed: 0 },
  },
  quota: { at_limit: 7 },
  generated_at: '2026-11-16T03:00:00',
}

async function open() {
  const w = mount(AdminPage, { global: { stubs: { Icon: true } } })
  await flushPromises()
  return w
}

beforeEach(() => {
  get.mockReset()
  post.mockReset()
  get.mockResolvedValue({ data: DATA })
})

function monthDays(n, key, last) {
  return Array.from({ length: n }, (_, i) => ({ date: `2026-10-${String(i + 1).padStart(2, '0')}`, [key]: i === n - 1 ? last : 0 }))
}
function yearMonths(key, last) {
  return Array.from({ length: 12 }, (_, i) => ({ date: `2026-${String(i + 1).padStart(2, '0')}-01`, [key]: i === 11 ? last : 0 }))
}
const PERIOD = (o = {}) => ({ mode: 'last30', year: null, month: null, label: '30 hari terakhir', granularity: 'day', tables_label: 'Seluruh waktu', available_years: [2025, 2026], ...o })
const WITH_PERIOD = { ...DATA, period: PERIOD() }
const MONTH_DATA = {
  ...DATA,
  users: { ...DATA.users, registered: 4, signups: monthDays(31, 'count', 4) },
  revenue: { ...DATA.revenue, paid_in_period: 122_000, per_day: monthDays(31, 'amount', 59_000) },
  documents: { ...DATA.documents, total: 3, uploads: monthDays(31, 'count', 3) },
  period: PERIOD({ mode: 'month', year: 2026, month: 10, label: 'Oktober 2026', tables_label: 'Oktober 2026' }),
}
const YEAR_DATA = {
  ...DATA,
  users: { ...DATA.users, registered: 9, signups: yearMonths('count', 2) },
  revenue: { ...DATA.revenue, paid_in_period: 500_000, per_day: yearMonths('amount', 59_000) },
  documents: { ...DATA.documents, total: 20, uploads: yearMonths('count', 3) },
  quota: { at_limit: null },
  period: PERIOD({ mode: 'year', year: 2026, label: 'Tahun 2026', granularity: 'month', tables_label: 'Tahun 2026' }),
}

function serveByPeriod() {
  get.mockImplementation(async (url, config) => {
    const params = config?.params ?? {}
    if (params.month) return { data: MONTH_DATA }
    if (params.year) return { data: YEAR_DATA }
    return { data: WITH_PERIOD }
  })
}
const select = (w, id) => w.find(`#${id}`)
const overviewCalls = () => get.mock.calls.filter(([url]) => url === '/admin/overview')

describe('filter bulan dan tahun', () => {
  beforeEach(serveByPeriod)

  it('tanpa pilihan memanggil endpoint tanpa parameter', async () => {
    await open()
    expect(overviewCalls()).toHaveLength(1)
    expect(get).toHaveBeenCalledWith('/admin/overview', { params: { include_admin: true } })
  })

  it('menawarkan 30 hari terakhir dan tahun-tahun yang tersedia', async () => {
    const w = await open()
    const options = select(w, 'periode-tahun').findAll('option').map((o) => o.text())
    expect(options).toEqual(['30 hari terakhir', '2025', '2026'])
    expect(select(w, 'periode-tahun').element.value).toBe('')
  })

  it('pilihan bulan nonaktif sampai tahun dipilih dan memuat dua belas bulan', async () => {
    const w = await open()
    expect(select(w, 'periode-bulan').attributes('disabled')).toBeDefined()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    expect(select(w, 'periode-bulan').attributes('disabled')).toBeUndefined()
    const months = select(w, 'periode-bulan').findAll('option').map((o) => o.text())
    expect(months[0]).toBe('Semua bulan')
    expect(months).toHaveLength(13)
    expect(months[11]).toBe('November')
  })

  it('memilih tahun mengirim year saja', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview', { params: { year: 2026, include_admin: true } })
  })

  it('memilih bulan mengirim year dan month', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    await select(w, 'periode-bulan').setValue('10')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview', { params: { year: 2026, month: 10, include_admin: true } })
  })

  it('kembali ke 30 hari terakhir menghapus bulan dan tidak mengirim parameter', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    await select(w, 'periode-bulan').setValue('10')
    await flushPromises()
    await select(w, 'periode-tahun').setValue('')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview', { params: { include_admin: true } })
    expect(select(w, 'periode-bulan').element.value).toBe('')
    expect(select(w, 'periode-bulan').attributes('disabled')).toBeDefined()
  })

  it('mengganti tahun mengosongkan bulan yang terpilih', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    await select(w, 'periode-bulan').setValue('10')
    await flushPromises()
    await select(w, 'periode-tahun').setValue('2025')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview', { params: { year: 2025, include_admin: true } })
  })

  it('mode bulan: label periode, tiga puluh satu batang, dan angka periode pada kartu', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    await select(w, 'periode-bulan').setValue('10')
    await flushPromises()
    const charts = w.findAll('[role="img"]')
    expect(charts[0].findAll('[data-test="bar"]')).toHaveLength(31)
    expect(charts[0].attributes('aria-label')).toContain('Oktober 2026')
    expect(w.text()).toContain('Pendapatan Oktober 2026')
    expect(w.text()).toContain('Rp 122.000')
    expect(w.text()).toContain('4 pendaftar')
  })

  it('mode tahun: dua belas batang berlabel bulan dan kartu kuota tanpa angka', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    const charts = w.findAll('[role="img"]')
    expect(charts[0].findAll('[data-test="bar"]')).toHaveLength(12)
    expect(charts[0].attributes('aria-label')).toContain('Tahun 2026')
    expect(w.text()).toContain('Pilih satu bulan')
    const quota = w.findAll('article').find((a) => a.text().includes('Mentok kuota'))
    expect(quota.text()).toContain('-')
    expect(w.text()).toContain('Jan 2026')
  })

  it('tabel menyebut periodenya', async () => {
    const w = await open()
    expect(w.text()).toContain('Periode: Seluruh waktu')
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    await select(w, 'periode-bulan').setValue('10')
    await flushPromises()
    expect(w.text()).toContain('Periode: Oktober 2026')
  })

  it('gagal memuat periode menampilkan pesan dan tetap memperlihatkan data sebelumnya', async () => {
    const w = await open()
    get.mockRejectedValue(new Error('mati'))
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('Gagal memuat periode')
    expect(w.text()).toContain('Total akun pengguna')
  })

  it('respons lama tanpa objek period tetap tampil sebagai 30 hari terakhir', async () => {
    get.mockResolvedValue({ data: DATA })
    const w = await open()
    expect(w.text()).toContain('Rp 350.000')
    expect(w.findAll('[role="img"]')[0].attributes('aria-label')).toContain('30 hari terakhir')
    expect(select(w, 'periode-tahun').findAll('option').map((o) => o.text())).toEqual(['30 hari terakhir'])
  })

  it('tidak menampilkan data pribadi pada mode apa pun', async () => {
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    expect(w.html()).not.toMatch(/[\w.-]+@[\w-]+\.|\.pdf/i)
  })
})

const CHECK = (o = {}) => ({
  buyer_name: 'Pembeli Uji', buyer_email: 'pembeli@example.com',
  events: [
    { at: '2026-11-20T03:00:00', source: 'checkout', gateway_status: null, amount: null, method: null, note: 'Pesanan dibuat (Snap)', by_admin: false },
    { at: '2026-11-20T03:05:00', source: 'webhook', gateway_status: 'settlement', amount: 29_000, method: 'QRIS', note: 'Notifikasi diterima', by_admin: false },
  ],
  order_id: 'NAR-1-abc', provider: 'midtrans', kind: 'upgrade', plan: 'middle', quantity: 1,
  local_status: 'expired', local_amount: 29_000, local_method: null,
  created_at: '2026-11-20T03:00:00', expires_at: '2026-11-21T03:00:00', paid_at: null,
  gateway: { checked: true, status: 'paid', raw_status: 'settlement', amount: 29_000, method: 'GoPay' },
  can_sync: true, applied: false, message: 'Midtrans mencatat pembayaran ini lunas, tetapi di NARAtive belum berhasil. Tekan Sinkronkan untuk mencatatnya.',
  ...o,
})

function serveChecks(inspect = CHECK(), synced = CHECK({ local_status: 'paid', can_sync: false, applied: true, message: 'Pembayaran dicatat berhasil; paket atau analisis pengguna sudah diterapkan dan invoice dikirim.' })) {
  get.mockImplementation(async (url) => {
    if (url.startsWith('/admin/payments/')) {
      if (inspect instanceof Error) throw inspect
      return { data: inspect }
    }
    return { data: DATA }
  })
  post.mockImplementation(async () => {
    if (synced instanceof Error) throw synced
    return { data: synced }
  })
}
const failure = (status) => Object.assign(new Error('x'), { response: { status } })

async function lookUp(w, id = 'NAR-1-abc') {
  await w.find('#cek-pesanan').setValue(id)
  await w.find('form').trigger('submit')
  await flushPromises()
}

describe('periksa pembayaran', () => {
  it('menampilkan kolom nomor pesanan dengan tombol yang terkunci sampai diisi', async () => {
    serveChecks()
    const w = await open()
    expect(w.text()).toContain('Periksa pembayaran')
    expect(w.find('form button').attributes('disabled')).toBeDefined()
    await w.find('#cek-pesanan').setValue('NAR-1-abc')
    expect(w.find('form button').attributes('disabled')).toBeUndefined()
  })

  it('memeriksa nomor pesanan tanpa spasi di tepi dan menampilkan dua sisi', async () => {
    serveChecks()
    const w = await open()
    await lookUp(w, '  NAR-1-abc  ')
    expect(get).toHaveBeenCalledWith('/admin/payments/NAR-1-abc')
    const local = w.find('[data-test="check-local"]').text()
    expect(local).toContain('Kedaluwarsa')
    expect(local).toContain('Rp 29.000')
    const gateway = w.find('[data-test="check-gateway"]').text()
    expect(gateway).toContain('Dibayar (settlement)')
    expect(gateway).toContain('Rp 29.000')
    expect(gateway).toContain('GoPay')
  })

  it('menampilkan pesan dan tombol Sinkronkan hanya bila bisa disinkronkan', async () => {
    serveChecks()
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="check-message"]').text()).toContain('Tekan Sinkronkan')
    expect(w.find('[data-test="sync"]').exists()).toBe(true)
  })

  it('tanpa tombol Sinkronkan bila tidak bisa', async () => {
    serveChecks(CHECK({ can_sync: false, message: 'Midtrans belum mencatat pembayaran lunas untuk pesanan ini.' }))
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="sync"]').exists()).toBe(false)
    expect(w.find('[data-test="check-message"]').text()).toContain('belum mencatat')
  })

  it('sisi Midtrans yang tidak diperiksa dinyatakan begitu', async () => {
    serveChecks(CHECK({ provider: 'simulated', can_sync: false, gateway: { checked: false, status: null, raw_status: null, amount: null, method: null }, message: 'Pesanan ini berasal dari mode simulasi; tidak ada data di Midtrans.' }))
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="check-gateway"]').text()).toContain('Tidak diperiksa')
  })

  it('Sinkronkan memanggil endpoint sinkron lalu menampilkan hasil dan menyembunyikan tombolnya', async () => {
    serveChecks()
    const w = await open()
    await lookUp(w)
    await w.find('[data-test="sync"]').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/admin/payments/NAR-1-abc/sync')
    expect(w.find('[data-test="check-message"]').text()).toContain('Pembayaran dicatat berhasil')
    expect(w.find('[data-test="check-local"]').text()).toContain('Dibayar')
    expect(w.find('[data-test="sync"]').exists()).toBe(false)
  })

  it('nomor yang tidak ada menampilkan pesan dan tidak menyisakan hasil lama', async () => {
    serveChecks()
    const w = await open()
    await lookUp(w)
    serveChecks(failure(404))
    await lookUp(w, 'NAR-9-zzz')
    expect(w.find('[data-test="check-error"]').text()).toBe('Pesanan tidak ditemukan.')
    expect(w.find('[data-test="check-result"]').exists()).toBe(false)
  })

  it('galat lain menampilkan pesan umum', async () => {
    serveChecks(failure(500))
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="check-error"]').text()).toBe('Gagal memeriksa pesanan.')
  })

  it('sinkron yang gagal menampilkan pesan, hasil periksa tetap ada, dan tombol bisa dipakai lagi', async () => {
    serveChecks(CHECK(), failure(500))
    const w = await open()
    await lookUp(w)
    await w.find('[data-test="sync"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="check-error"]').text()).toBe('Gagal memeriksa pesanan.')
    expect(w.find('[data-test="check-result"]').exists()).toBe(true)
    expect(w.find('[data-test="sync"]').attributes('disabled')).toBeUndefined()
  })

  it('menampilkan pembeli dan riwayat kejadian sebagai bukti', async () => {
    serveChecks()
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="check-buyer"]').text()).toBe('Pembeli: Pembeli Uji · pembeli@example.com')
    const events = w.findAll('[data-test="check-event"]')
    expect(events).toHaveLength(2)
    expect(events[0].text()).toContain('Pesanan dibuat')
    expect(events[0].text()).toContain('Pesanan dibuat (Snap)')
    expect(events[1].text()).toContain('Notifikasi Midtrans')
    expect(events[1].text()).toContain('Midtrans: settlement · Rp 29.000 · QRIS')
  })

  it('menandai tindakan admin pada riwayat', async () => {
    const events = [{ at: '2026-11-21T03:00:00', source: 'admin_sync', gateway_status: 'settlement', amount: 29_000, method: null, note: 'Pembayaran dicatat berhasil', by_admin: true }]
    serveChecks(CHECK({ events }))
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="by-admin"]').text()).toBe('admin')
    expect(w.text()).toContain('Sinkronisasi admin')
  })

  it('pesanan tanpa kejadian menyatakannya', async () => {
    serveChecks(CHECK({ events: [] }))
    const w = await open()
    await lookUp(w)
    expect(w.find('[data-test="check-events"]').text()).toContain('Belum ada kejadian tercatat.')
  })

  it('riwayat ikut diperbarui setelah sinkronisasi', async () => {
    const after = CHECK({
      local_status: 'paid', can_sync: false, applied: true, message: 'Pembayaran dicatat berhasil; paket atau analisis pengguna sudah diterapkan dan invoice dikirim.',
      events: [...CHECK().events, { at: '2026-11-21T03:00:00', source: 'admin_sync', gateway_status: 'settlement', amount: 29_000, method: 'QRIS', note: 'Pembayaran dicatat berhasil', by_admin: true }],
    })
    serveChecks(CHECK(), after)
    const w = await open()
    await lookUp(w)
    await w.find('[data-test="sync"]').trigger('click')
    await flushPromises()
    expect(w.findAll('[data-test="check-event"]')).toHaveLength(3)
    expect(w.find('[data-test="by-admin"]').exists()).toBe(true)
  })
})

const ROW = (o = {}) => ({
  order_id: 'NAR-1-aaa', kind: 'upgrade', plan: 'middle', quantity: 1, amount: 29_000, status: 'pending', method: null, provider: 'midtrans',
  created_at: '2026-11-20T03:00:00', expires_at: '2026-11-21T03:00:00', paid_at: null, waiting_minutes: 90, overdue: false,
  buyer_name: 'Pembeli Uji', buyer_email: 'pembeli@example.com', ...o,
})

function serveLists(listing = { total: 1, items: [ROW()] }, checkData = CHECK()) {
  get.mockImplementation(async (url, config) => {
    if (url === '/admin/payments') {
      if (listing instanceof Error) throw listing
      return { data: typeof listing === 'function' ? listing(config?.params) : listing }
    }
    if (url.startsWith('/admin/payments/')) return { data: checkData }
    if (config?.params?.month) return { data: MONTH_DATA }
    if (config?.params?.year) return { data: YEAR_DATA }
    return { data: WITH_PERIOD }
  })
}
const statusButton = (w, label) => w.findAll('[data-test="status-row"]').find((b) => b.text().includes(label))

describe('daftar pesanan per status', () => {
  it('semua baris status pada tabel Transaksi dapat ditekan', async () => {
    serveLists()
    const w = await open()
    const labels = w.findAll('[data-test="status-row"]').map((b) => b.text())
    expect(labels).toEqual(['Dibayar', 'Menunggu', 'Gagal', 'Kedaluwarsa', 'Dibatalkan'])
    expect(w.find('[data-test="payment-list"]').exists()).toBe(false)
  })

  it('menekan status memuat daftarnya dengan status itu dan batas 50', async () => {
    serveLists()
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/payments', { params: { status: 'pending', limit: 50 } })
    expect(w.find('[data-test="payment-list"] h3').text()).toBe('Pesanan Menunggu (1)')
  })

  it('tiap baris memuat nomor pesanan, nominal, jenis, metode, waktu, dan pembeli', async () => {
    serveLists()
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    const row = w.find('[data-test="payment-row"]').text()
    for (const part of ['NAR-1-aaa', 'Rp 29.000', 'Paket Middle (30 hari)', 'Metode belum dipilih', 'Pembeli Uji', 'pembeli@example.com', 'Menunggu 1 jam']) expect(row).toContain(part)
  })

  it('pesanan yang sudah punya metode menampilkannya dan jenis analisis tambahan ditulis dengan jumlahnya', async () => {
    serveLists({ total: 1, items: [ROW({ kind: 'pay_per_check', plan: null, quantity: 3, amount: 15_000, method: 'GoPay', status: 'paid', waiting_minutes: null })] })
    const w = await open()
    await statusButton(w, 'Dibayar').trigger('click')
    await flushPromises()
    const row = w.find('[data-test="payment-row"]').text()
    expect(row).toContain('3 analisis tambahan')
    expect(row).toContain('GoPay')
    expect(row).not.toContain('Menunggu')
  })

  it('pesanan menunggu yang lewat batas waktu ditandai dengan lama menunggunya', async () => {
    serveLists({ total: 2, items: [ROW({ order_id: 'NAR-1-bbb', overdue: true, waiting_minutes: 1500 }), ROW({ order_id: 'NAR-1-ccc' })] })
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    const flagged = w.findAll('[data-test="overdue"]')
    expect(flagged).toHaveLength(1)
    expect(flagged[0].text()).toBe('Lewat batas waktu, menunggu 1 hari')
  })

  it('lama menunggu memakai menit, jam, atau hari', async () => {
    serveLists({ total: 3, items: [ROW({ order_id: 'a', waiting_minutes: 20 }), ROW({ order_id: 'b', waiting_minutes: 130 }), ROW({ order_id: 'c', waiting_minutes: 3000 })] })
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    const rows = w.findAll('[data-test="payment-row"]').map((r) => r.text())
    expect(rows[0]).toContain('Menunggu 20 menit')
    expect(rows[1]).toContain('Menunggu 2 jam')
    expect(rows[2]).toContain('Menunggu 2 hari')
  })

  it('memberi tahu bila hanya sebagian yang ditampilkan', async () => {
    serveLists({ total: 120, items: [ROW()] })
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="list-more"]').text()).toBe('Menampilkan 1 dari 120 pesanan terbaru.')
  })

  it('daftar kosong dinyatakan', async () => {
    serveLists({ total: 0, items: [] })
    const w = await open()
    await statusButton(w, 'Gagal').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="payment-list"]').text()).toContain('Tidak ada pesanan.')
  })

  it('gagal memuat daftar menampilkan pesan', async () => {
    serveLists(new Error('mati'))
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="list-error"]').text()).toBe('Gagal memuat daftar pesanan.')
  })

  it('menekan status yang sama lagi atau tombol Tutup menutup daftar', async () => {
    serveLists()
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    await statusButton(w, 'Menunggu').trigger('click')
    expect(w.find('[data-test="payment-list"]').exists()).toBe(false)
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    await w.find('[data-test="payment-list"] button').trigger('click')
    expect(w.find('[data-test="payment-list"]').exists()).toBe(false)
  })

  it('berpindah status memuat daftar status yang baru', async () => {
    serveLists((params) => ({ total: 1, items: [ROW({ order_id: `NAR-${params.status}`, status: params.status })] }))
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    await statusButton(w, 'Gagal').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="payment-list"] h3').text()).toBe('Pesanan Gagal (1)')
    expect(w.find('[data-test="payment-row"]').text()).toContain('NAR-failed')
  })

  it('mengikuti periode yang sedang dipilih', async () => {
    serveLists()
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    await select(w, 'periode-bulan').setValue('10')
    await flushPromises()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/payments', { params: { status: 'pending', limit: 50, year: 2026, month: 10 } })
  })

  it('mengganti periode menutup daftar yang sedang terbuka', async () => {
    serveLists()
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    expect(w.find('[data-test="payment-list"]').exists()).toBe(false)
  })

  it('tombol Periksa mengisi nomor pesanan dan langsung menampilkan hasilnya beserta pembeli dan riwayat', async () => {
    serveLists()
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    await w.find('[data-test="inspect-row"]').trigger('click')
    await flushPromises()
    expect(w.find('#cek-pesanan').element.value).toBe('NAR-1-aaa')
    expect(get).toHaveBeenLastCalledWith('/admin/payments/NAR-1-aaa')
    expect(w.find('[data-test="check-buyer"]').text()).toContain('pembeli@example.com')
    expect(w.findAll('[data-test="check-event"]')).toHaveLength(2)
  })

  it('tanpa membuka daftar tidak ada nama atau email siapa pun di halaman', async () => {
    serveLists()
    const w = await open()
    expect(w.html()).not.toMatch(/[\w.-]+@[\w-]+\.|\.pdf/i)
  })
})

describe('akun yang sudah dihapus (soft delete)', () => {
  it('kartu pertama menyebut jumlah akun dihapus hanya bila ada', async () => {
    get.mockResolvedValue({ data: { ...DATA, users: { ...DATA.users, deleted: 3 } } })
    expect((await open()).text()).toContain('2 tidak aktif, 3 akun dihapus')
  })

  it('tanpa akun dihapus catatannya tidak berubah', async () => {
    get.mockResolvedValue({ data: { ...DATA, users: { ...DATA.users, deleted: 0 } } })
    const text = (await open()).text()
    expect(text).toContain('2 tidak aktif')
    expect(text).not.toContain('akun dihapus')
  })

  it('catatan dan jumlah pendaftar periode tetap tampil bersama jumlah akun dihapus', async () => {
    get.mockImplementation(async (url, config) => ({ data: config?.params?.year ? { ...YEAR_DATA, users: { ...YEAR_DATA.users, deleted: 2 } } : WITH_PERIOD }))
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    expect(w.text()).toContain('2 tidak aktif, 2 akun dihapus, 9 pendaftar Tahun 2026')
  })

  it('daftar pesanan menampilkan Akun terhapus dan waktunya menggantikan nama dan email', async () => {
    serveLists({ total: 1, items: [ROW({ buyer_name: 'Akun terhapus', buyer_email: 'akun-terhapus-7@terhapus.invalid', buyer_deleted_at: '2026-11-25T08:00:00' })] })
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    const row = w.find('[data-test="payment-row"]').text()
    expect(w.find('[data-test="buyer-deleted"]').text()).toContain('Akun terhapus · dihapus')
    expect(row).not.toContain('terhapus.invalid')
  })

  it('pemeriksaan pesanan akun terhapus menampilkan penghapusan dan tetap memuat riwayat', async () => {
    serveLists({ total: 0, items: [] }, CHECK({ buyer_name: 'Akun terhapus', buyer_email: 'akun-terhapus-7@terhapus.invalid', buyer_deleted_at: '2026-11-25T08:00:00' }))
    const w = await open()
    await w.find('#cek-pesanan').setValue('NAR-1-abc')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('[data-test="check-buyer"]').text()).toContain('Akun terhapus · dihapus')
    expect(w.find('[data-test="check-buyer"]').text()).not.toContain('terhapus.invalid')
    expect(w.findAll('[data-test="check-event"]')).toHaveLength(2)
  })

  it('pembeli yang masih ada tetap ditampilkan dengan nama dan emailnya', async () => {
    serveLists({ total: 1, items: [ROW({ buyer_deleted_at: null })] })
    const w = await open()
    await statusButton(w, 'Menunggu').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="buyer-deleted"]').exists()).toBe(false)
    expect(w.find('[data-test="payment-row"]').text()).toContain('pembeli@example.com')
  })
})

describe('grafik dengan sumbu', () => {
  const chartOf = (w, i) => w.findAll('article').filter((a) => a.find('[data-test="y-axis"]').exists())[i]
  const labels = (chart, test) => chart.findAll(`[data-test="${test}"]`).map((l) => l.text())

  it('menjelaskan arti tiap batang dan satuannya di bawah judul', async () => {
    const w = await open()
    expect(chartOf(w, 0).find('[data-test="chart-caption"]').text()).toBe('Jumlah pendaftar baru per hari')
    expect(chartOf(w, 1).find('[data-test="chart-caption"]').text()).toBe('Uang masuk (Rp) per hari')
    expect(chartOf(w, 2).find('[data-test="chart-caption"]').text()).toBe('Jumlah e-book diunggah per hari')
  })

  it('sumbu Y untuk hitungan besar memuat nol, tengah, dan nilai tertinggi', async () => {
    const w = await open()
    expect(labels(chartOf(w, 0), 'y-label')).toEqual(['0', '3', '5'])
  })

  it('sumbu Y untuk hitungan kecil memuat setiap bilangan bulat', async () => {
    const w = await open()
    expect(labels(chartOf(w, 2), 'y-label')).toEqual(['0', '1', '2', '3'])
  })

  it('sumbu Y untuk uang memakai singkatan rupiah yang mudah dibaca', async () => {
    const w = await open()
    expect(labels(chartOf(w, 1), 'y-label')).toEqual(['Rp 0', 'Rp 30 rb', 'Rp 59 rb'])
  })

  it('lebar kolom sumbu Y mengikuti isinya agar grafik mengisi kartu tanpa ruang kosong di kiri', async () => {
    const w = await open()
    const width = (i) => chartOf(w, i).find('[data-test="y-axis"]').attributes('style')
    expect(width(0)).toContain('width: 2ch')
    expect(width(2)).toContain('width: 2ch')
    expect(width(1)).toContain('width: 9ch')
  })

  it('kolom sumbu Y melebar untuk angka dua digit', async () => {
    const big = { ...DATA, users: { ...DATA.users, signups: days('count', 12) } }
    get.mockResolvedValue({ data: big })
    const w = await open()
    expect(chartOf(w, 0).find('[data-test="y-axis"]').attributes('style')).toContain('width: 3ch')
  })

  it('sumbu Y disembunyikan dari pembaca layar karena grafik sudah punya label ringkas', async () => {
    const w = await open()
    expect(chartOf(w, 0).find('[data-test="y-axis"]').attributes('aria-hidden')).toBe('true')
    expect(w.findAll('[role="img"]')).toHaveLength(3)
  })

  it('sumbu X harian memuat tanggal awal, beberapa tanggal di tengah, dan tanggal akhir', async () => {
    const w = await open()
    const x = labels(chartOf(w, 0), 'x-label')
    expect(x[0]).toBe('1 Okt')
    expect(x[x.length - 1]).toBe('30 Okt')
    expect(x.length).toBeGreaterThanOrEqual(5)
    expect(x.length).toBeLessThanOrEqual(8)
  })

  it('sumbu X tahunan memuat dua belas bulan dengan tahun hanya di yang pertama', async () => {
    get.mockImplementation(async (url, config) => ({ data: config?.params?.year ? YEAR_DATA : WITH_PERIOD }))
    const w = await open()
    await select(w, 'periode-tahun').setValue('2026')
    await flushPromises()
    const x = labels(chartOf(w, 0), 'x-label')
    expect(x).toHaveLength(12)
    expect(x[0]).toBe('Jan 2026')
    expect(x[1]).toBe('Feb')
    expect(chartOf(w, 0).find('[data-test="chart-caption"]').text()).toContain('per bulan')
  })

  it('nilai batang yang tidak nol ditulis di atas batangnya untuk hitungan, bukan untuk uang', async () => {
    const w = await open()
    expect(labels(chartOf(w, 0), 'bar-value')).toEqual(['5'])
    expect(labels(chartOf(w, 2), 'bar-value')).toEqual(['3'])
    expect(chartOf(w, 1).find('[data-test="bar-value"]').exists()).toBe(false)
  })

  it('tetap ada tiga puluh batang dan batang tidak bernilai tetap tipis', async () => {
    const w = await open()
    const bars = chartOf(w, 0).findAll('[data-test="bar"]')
    expect(bars).toHaveLength(30)
    expect(bars[0].attributes('style')).toContain('height: 1%')
    expect(bars[29].attributes('style')).toContain('height: 100%')
  })
})

describe('pilihan periode', () => {
  it('panah pilihan memakai ikon sendiri dengan jarak dari tepi, bukan panah bawaan peramban', async () => {
    const w = await open()
    for (const id of ['periode-tahun', 'periode-bulan']) {
      const el = w.find(`#${id}`)
      expect(el.classes()).toContain('appearance-none')
      expect(el.element.parentElement.querySelector('icon-stub[icon="lucide:chevron-down"]')).not.toBeNull()
    }
  })
})

describe('AdminPage', () => {
  it('memuat dari endpoint admin', async () => {
    await open()
    expect(get).toHaveBeenCalledWith('/admin/overview', { params: { include_admin: true } })
  })

  it('menampilkan keadaan memuat', () => {
    get.mockReturnValue(new Promise(() => {}))
    const w = mount(AdminPage, { global: { stubs: { Icon: true } } })
    expect(w.text()).toContain('Memuat')
  })

  it('kartu ringkas memuat angka utama', async () => {
    const text = (await open()).text()
    expect(text).toContain('42')
    expect(text).toContain('Rp 350.000')
    expect(text).toContain('77')
    expect(text).toContain('7')
  })

  it('sebaran paket tampil', async () => {
    const text = (await open()).text()
    expect(text).toContain('Standard')
    expect(text).toContain('30')
    expect(text).toContain('Middle')
    expect(text).toContain('High')
  })

  it('tiga grafik batang 30 hari dengan label aksesibel', async () => {
    const w = await open()
    const charts = w.findAll('[role="img"]')
    expect(charts).toHaveLength(3)
    expect(charts[0].attributes('aria-label')).toContain('Pendaftar')
    expect(charts[0].attributes('aria-label')).toContain('5')
    expect(charts[1].attributes('aria-label')).toContain('Rp 59.000')
    expect(charts[2].attributes('aria-label')).toContain('Unggahan')
    expect(charts[0].findAll('[data-test="bar"]')).toHaveLength(30)
  })

  it('tabel status transaksi dan dokumen', async () => {
    const text = (await open()).text()
    expect(text).toContain('Dibayar')
    expect(text).toContain('Menunggu')
    expect(text).toContain('Selesai')
    expect(text).toContain('Gagal')
    expect(text).toContain('70')
  })

  it('alasan gagal teratas tampil dengan jumlahnya', async () => {
    const text = (await open()).text()
    expect(text).toContain('PDF terenkripsi')
    expect(text).toContain('Teks tidak terbaca')
  })

  it('tanpa alasan gagal menampilkan keterangan kosong', async () => {
    get.mockResolvedValue({ data: { ...DATA, documents: { ...DATA.documents, failure_reasons: [] } } })
    expect((await open()).text()).toContain('Belum ada e-book yang gagal.')
  })

  it('403 menampilkan pesan khusus admin', async () => {
    get.mockRejectedValue({ response: { status: 403, data: { detail: 'Fitur ini khusus admin.' } } })
    expect((await open()).text()).toContain('Halaman ini khusus admin.')
  })

  it('galat lain menampilkan pesan gagal', async () => {
    get.mockRejectedValue(new Error('mati'))
    expect((await open()).text()).toContain('Gagal mengambil data admin.')
  })

  it('tombol muat ulang mengambil data lagi', async () => {
    const w = await open()
    await w.findAll('button').find((b) => b.text().includes('Muat ulang')).trigger('click')
    await flushPromises()
    expect(overviewCalls()).toHaveLength(2)
  })

  it('tidak menampilkan data pribadi', async () => {
    const w = await open()
    expect(w.html()).not.toMatch(/[\w.-]+@[\w-]+\.|\.pdf/i)
  })
})

const ACCOUNT = (o = {}) => ({
  id: 7, masked_email: 'p***i@e***.com', masked_name: 'P*** A***', tier: 'middle', role: 'user',
  created_at: '2026-10-01T03:00:00', status: 'active', last_action: null, ...o,
})
const AUDIT_ROW = (o = {}) => ({ action: 'suspend', reason: 'Melanggar aturan', at: '2026-11-25T03:00:00', admin_name: 'Pemilik', masked_email: 'p***i@e***.com', ...o })

function serveAccounts(state = {}) {
  const s = { lookup: ACCOUNT(), act: { id: 7, status: 'suspended' }, audit: [], ...state }
  get.mockImplementation(async (url) => {
    if (url === '/admin/audit') {
      if (s.audit instanceof Error) throw s.audit
      return { data: s.audit }
    }
    return { data: DATA }
  })
  post.mockImplementation(async (url) => {
    const result = url === '/admin/accounts/lookup' ? s.lookup : s.act
    if (result instanceof Error) throw result
    return { data: result }
  })
  return s
}

async function search(w, email = ' pengguna.asli@example.com ') {
  await w.find('#cari-akun').setValue(email)
  await w.find('[data-test="account-form"]').trigger('submit')
  await flushPromises()
}

const el = (w, name) => w.find(`[data-test="${name}"]`)

describe('kelola akun (UC-16)', () => {
  it('menampilkan kartu dengan tombol Cari terkunci sampai diisi', async () => {
    serveAccounts()
    const w = await open()
    expect(w.text()).toContain('Kelola akun')
    expect(el(w, 'account-search').attributes('disabled')).toBeDefined()
    await w.find('#cari-akun').setValue('a@b.co')
    expect(el(w, 'account-search').attributes('disabled')).toBeUndefined()
  })

  it('tanpa pencarian tidak ada hasil dan tidak ada panggilan pencarian', async () => {
    serveAccounts()
    const w = await open()
    expect(el(w, 'account-result').exists()).toBe(false)
    expect(post).not.toHaveBeenCalled()
  })

  it('mengirim alamat yang dirapikan dan menampilkan hasil yang disamarkan', async () => {
    serveAccounts()
    const w = await open()
    await search(w)
    expect(post).toHaveBeenCalledWith('/admin/accounts/lookup', { email: 'pengguna.asli@example.com' })
    expect(el(w, 'account-masked-email').text()).toBe('p***i@e***.com')
    expect(el(w, 'account-masked-name').text()).toBe('P*** A***')
    expect(el(w, 'account-status').text()).toBe('Aktif')
    expect(w.text()).toContain('Middle')
    expect(w.text()).not.toContain('pengguna.asli@example.com')
  })

  it('akun tidak ditemukan menampilkan pesan dan tidak ada hasil', async () => {
    serveAccounts({ lookup: failure(404) })
    const w = await open()
    await search(w)
    expect(el(w, 'account-error').text()).toBe('Akun tidak ditemukan.')
    expect(el(w, 'account-result').exists()).toBe(false)
  })

  it('galat lain memakai pesan server bila ada, selain itu pesan umum', async () => {
    serveAccounts({ lookup: Object.assign(new Error('x'), { response: { status: 403, data: { detail: 'Fitur ini khusus admin.' } } }) })
    const w = await open()
    await search(w)
    expect(el(w, 'account-error').text()).toBe('Fitur ini khusus admin.')
    serveAccounts({ lookup: new Error('mati') })
    await search(w)
    expect(el(w, 'account-error').text()).toBe('Gagal mencari akun.')
  })

  it('tombol Tangguhkan terkunci sampai alasan minimal lima karakter', async () => {
    serveAccounts()
    const w = await open()
    await search(w)
    expect(el(w, 'suspend').attributes('disabled')).toBeDefined()
    await w.find('#alasan-akun').setValue('  abcd  ')
    expect(el(w, 'suspend').attributes('disabled')).toBeDefined()
    await w.find('#alasan-akun').setValue('  abcde  ')
    expect(el(w, 'suspend').attributes('disabled')).toBeUndefined()
  })

  it('menangguhkan mengirim alasan yang dirapikan, lalu memuat ulang akun dan log', async () => {
    const state = serveAccounts({ audit: [] })
    const w = await open()
    await search(w)
    await w.find('#alasan-akun').setValue('  Melanggar aturan  ')
    state.lookup = ACCOUNT({ status: 'suspended', last_action: { action: 'suspend', reason: 'Melanggar aturan', at: '2026-11-26T03:00:00' } })
    state.audit = [AUDIT_ROW()]
    await el(w, 'suspend').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/admin/accounts/7/suspend', { reason: 'Melanggar aturan' })
    expect(el(w, 'account-notice').text()).toContain('ditangguhkan')
    expect(el(w, 'account-status').text()).toBe('Ditangguhkan')
    expect(el(w, 'account-last').text()).toContain('Melanggar aturan')
    expect(el(w, 'reactivate').exists()).toBe(true)
    expect(el(w, 'suspend').exists()).toBe(false)
    expect(w.findAll('[data-test="audit-row"]')).toHaveLength(1)
  })

  it('akun yang ditangguhkan bisa diaktifkan kembali tanpa alasan', async () => {
    const state = serveAccounts({ lookup: ACCOUNT({ status: 'suspended' }), act: { id: 7, status: 'active' } })
    const w = await open()
    await search(w)
    expect(el(w, 'suspend').exists()).toBe(false)
    expect(el(w, 'reactivate').attributes('disabled')).toBeUndefined()
    state.lookup = ACCOUNT()
    await el(w, 'reactivate').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/admin/accounts/7/reactivate', { reason: '' })
    expect(el(w, 'account-notice').text()).toContain('diaktifkan kembali')
    expect(el(w, 'account-status').text()).toBe('Aktif')
  })

  it('galat saat menangguhkan menampilkan pesan server dan akun tetap tampil', async () => {
    serveAccounts({ act: Object.assign(new Error('x'), { response: { status: 409, data: { detail: 'Akun ini sudah ditangguhkan.' } } }) })
    const w = await open()
    await search(w)
    await w.find('#alasan-akun').setValue('Alasan cukup')
    await el(w, 'suspend').trigger('click')
    await flushPromises()
    expect(el(w, 'account-error').text()).toBe('Akun ini sudah ditangguhkan.')
    expect(el(w, 'account-result').exists()).toBe(true)
  })

  it('akun admin tidak punya tombol penangguhan', async () => {
    serveAccounts({ lookup: ACCOUNT({ role: 'admin' }) })
    const w = await open()
    await search(w)
    expect(el(w, 'account-admin').text()).toBe('Akun admin tidak bisa ditangguhkan.')
    expect(el(w, 'suspend').exists()).toBe(false)
    expect(el(w, 'reactivate').exists()).toBe(false)
    expect(w.find('#alasan-akun').exists()).toBe(false)
  })

  it('menampilkan tindakan terakhir bila ada', async () => {
    serveAccounts({ lookup: ACCOUNT({ status: 'suspended', last_action: { action: 'suspend', reason: 'Spam', at: '2026-11-20T03:00:00' } }) })
    const w = await open()
    await search(w)
    expect(el(w, 'account-last').text()).toContain('Ditangguhkan')
    expect(el(w, 'account-last').text()).toContain('Spam')
  })

  it('pencarian baru menghapus pesan lama', async () => {
    const state = serveAccounts({ lookup: failure(404) })
    const w = await open()
    await search(w)
    expect(el(w, 'account-error').exists()).toBe(true)
    state.lookup = ACCOUNT()
    await search(w)
    expect(el(w, 'account-error').exists()).toBe(false)
    expect(el(w, 'account-result').exists()).toBe(true)
  })
})

describe('log tindakan admin', () => {
  it('memuat dua puluh tindakan terbaru saat halaman dibuka', async () => {
    serveAccounts()
    await open()
    expect(get).toHaveBeenCalledWith('/admin/audit', { params: { limit: 20 } })
  })

  it('tanpa tindakan menampilkan keterangan kosong', async () => {
    serveAccounts()
    expect(el(await open(), 'audit-log').text()).toContain('Belum ada tindakan.')
  })

  it('menampilkan tindakan, email tersamarkan, admin, dan alasan', async () => {
    serveAccounts({ audit: [AUDIT_ROW(), AUDIT_ROW({ action: 'reactivate', reason: '', masked_email: '' })] })
    const rows = (await open()).findAll('[data-test="audit-row"]')
    expect(rows).toHaveLength(2)
    expect(rows[0].text()).toContain('Ditangguhkan')
    expect(rows[0].text()).toContain('p***i@e***.com')
    expect(rows[0].text()).toContain('oleh Pemilik')
    expect(rows[0].text()).toContain('Melanggar aturan')
    expect(rows[1].text()).toContain('Diaktifkan kembali')
    expect(rows[1].text()).toContain('akun dihapus')
  })

  it('log yang gagal dimuat atau bentuknya salah tidak merusak halaman', async () => {
    serveAccounts({ audit: new Error('mati') })
    expect(el(await open(), 'audit-log').text()).toContain('Belum ada tindakan.')
    serveAccounts({ audit: { bukan: 'daftar' } })
    expect(el(await open(), 'audit-log').text()).toContain('Belum ada tindakan.')
  })
})

describe('pesanan yang perlu dicek', () => {
  const withNeeds = (n) => ({ ...DATA, revenue: { ...DATA.revenue, needs_check: n } })

  it('tanpa pesanan terlambat tidak ada peringatan', async () => {
    get.mockResolvedValue({ data: withNeeds(0) })
    expect(el(await open(), 'needs-check').exists()).toBe(false)
  })

  it('data lama tanpa angka tidak menampilkan peringatan', async () => {
    expect(el(await open(), 'needs-check').exists()).toBe(false)
  })

  it('menampilkan jumlah pesanan menunggu yang lewat batas waktu', async () => {
    get.mockResolvedValue({ data: withNeeds(3) })
    expect(el(await open(), 'needs-check').text()).toContain('3 pesanan menunggu sudah lewat batas waktu.')
  })

  it('tombolnya membuka daftar pesanan menunggu dan tidak menutupnya bila ditekan lagi', async () => {
    get.mockImplementation(async (url) => (url === '/admin/payments' ? { data: { total: 0, items: [] } } : { data: withNeeds(2) }))
    const w = await open()
    await el(w, 'needs-check-open').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/payments', { params: { status: 'pending', limit: 50 } })
    expect(el(w, 'payment-list').exists()).toBe(true)
    await el(w, 'needs-check-open').trigger('click')
    await flushPromises()
    expect(el(w, 'payment-list').exists()).toBe(true)
  })
})

describe('sertakan akun admin', () => {
  beforeEach(serveByPeriod)

  it('bawaannya tercentang dan meminta data dengan akun admin', async () => {
    const w = await open()
    expect(w.find('[data-test="include-admin"]').element.checked).toBe(true)
    expect(get).toHaveBeenCalledWith('/admin/overview', { params: { include_admin: true } })
  })

  it('mencabut centang memuat ulang tanpa parameter include_admin', async () => {
    const w = await open()
    await w.find('[data-test="include-admin"]').setValue(false)
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview')
  })

  it('mencentang lagi dan periode tetap terbawa', async () => {
    const w = await open()
    await w.find('#periode-tahun').setValue('2026')
    await flushPromises()
    await w.find('[data-test="include-admin"]').setValue(false)
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview', { params: { year: 2026 } })
    await w.find('[data-test="include-admin"]').setValue(true)
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/admin/overview', { params: { year: 2026, include_admin: true } })
  })
})
