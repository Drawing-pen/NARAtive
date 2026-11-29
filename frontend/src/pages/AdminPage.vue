<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '@/lib/api'
import { rupiah, formatDateTime, txItem } from '@/lib/content'

const data = ref(null)
const loading = ref(true)
const forbidden = ref(false)
const failed = ref(false)
const yearChoice = ref('')
const monthChoice = ref('')
const includeAdmin = ref(true)

const MONTHS = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']
const LAST30 = { mode: 'last30', label: '30 hari terakhir', granularity: 'day', tables_label: 'Seluruh waktu', available_years: [] }
const period = computed(() => data.value?.period ?? LAST30)

async function load() {
  closeList()
  loading.value = true
  forbidden.value = false
  failed.value = false
  try {
    const params = {}
    if (yearChoice.value) params.year = Number(yearChoice.value)
    if (yearChoice.value && monthChoice.value) params.month = Number(monthChoice.value)
    if (includeAdmin.value) params.include_admin = true
    data.value = (await (Object.keys(params).length ? api.get('/admin/overview', { params }) : api.get('/admin/overview'))).data
  } catch (e) {
    if (e?.response?.status === 403) forbidden.value = true
    else failed.value = true
  } finally {
    loading.value = false
  }
}

const listStatus = ref('')
const list = ref(null)
const listBusy = ref(false)
const listError = ref('')
const EVENT_SOURCE = {
  checkout: 'Pesanan dibuat',
  webhook: 'Notifikasi Midtrans',
  reconcile: 'Penelusuran status',
  user_check: 'Pengecekan pengguna',
  admin_sync: 'Sinkronisasi admin',
  settle: 'Dicatat sistem',
  simulate: 'Simulasi',
  cancel: 'Pembatalan',
  expire: 'Kedaluwarsa',
}
const statusLabel = computed(() => TX.find(([key]) => key === listStatus.value)?.[1] ?? '')

function closeList() {
  listStatus.value = ''
  list.value = null
  listError.value = ''
}

async function openList(key) {
  if (listStatus.value === key) return closeList()
  listStatus.value = key
  list.value = null
  listError.value = ''
  listBusy.value = true
  const params = { status: key, limit: 50 }
  if (yearChoice.value) params.year = Number(yearChoice.value)
  if (yearChoice.value && monthChoice.value) params.month = Number(monthChoice.value)
  try {
    list.value = (await api.get('/admin/payments', { params })).data
  } catch {
    listError.value = 'Gagal memuat daftar pesanan.'
  } finally {
    listBusy.value = false
  }
}

function waitingText(minutes) {
  if (minutes < 60) return `${minutes} menit`
  if (minutes < 1440) return `${Math.floor(minutes / 60)} jam`
  return `${Math.floor(minutes / 1440)} hari`
}

async function inspectRow(orderId) {
  orderInput.value = orderId
  await runCheck(false)
  document.getElementById('cek-pesanan')?.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
}

const orderInput = ref('')
const check = ref(null)
const checkBusy = ref(false)
const checkError = ref('')
const TX_LABEL = { paid: 'Dibayar', pending: 'Menunggu', failed: 'Gagal', expired: 'Kedaluwarsa', cancelled: 'Dibatalkan' }
const statusText = (key) => (key ? (TX_LABEL[key] ?? key) : '-')

async function runCheck(sync) {
  const id = encodeURIComponent(orderInput.value)
  checkBusy.value = true
  checkError.value = ''
  try {
    check.value = (await (sync ? api.post(`/admin/payments/${id}/sync`) : api.get(`/admin/payments/${id}`))).data
  } catch (e) {
    if (!sync) check.value = null
    checkError.value = e?.response?.status === 404 ? 'Pesanan tidak ditemukan.' : e?.response?.status === 403 ? 'Halaman ini khusus admin.' : 'Gagal memeriksa pesanan.'
  } finally {
    checkBusy.value = false
  }
}

function changeYear() {
  monthChoice.value = ''
  load()
}

const accountEmail = ref('')
const account = ref(null)
const accountBusy = ref(false)
const accountError = ref('')
const accountNotice = ref('')
const reasonText = ref('')
const audit = ref([])
const searchedEmail = ref('')
const ACTION_LABEL = { suspend: 'Ditangguhkan', reactivate: 'Diaktifkan kembali' }
const ACCOUNT_STATUS = { active: 'Aktif', suspended: 'Ditangguhkan' }
const tierName = (key) => TIERS.find(([k]) => k === key)?.[1] ?? key
const canSuspend = computed(() => reasonText.value.trim().length >= 5)

function accountFailure(e, fallback) {
  const detail = e?.response?.data?.detail
  return typeof detail === 'string' ? detail : fallback
}

async function loadAudit() {
  try {
    const rows = (await api.get('/admin/audit', { params: { limit: 20 } })).data
    audit.value = Array.isArray(rows) ? rows : []
  } catch {
    audit.value = []
  }
}

async function lookupAccount(email) {
  account.value = (await api.post('/admin/accounts/lookup', { email })).data
}

async function findAccount() {
  accountBusy.value = true
  accountError.value = ''
  accountNotice.value = ''
  try {
    searchedEmail.value = accountEmail.value.trim()
    await lookupAccount(searchedEmail.value)
    reasonText.value = ''
  } catch (e) {
    account.value = null
    accountError.value = e?.response?.status === 404 ? 'Akun tidak ditemukan.' : accountFailure(e, 'Gagal mencari akun.')
  } finally {
    accountBusy.value = false
  }
}

async function changeAccount(action) {
  accountBusy.value = true
  accountError.value = ''
  accountNotice.value = ''
  try {
    await api.post(`/admin/accounts/${account.value.id}/${action}`, { reason: reasonText.value.trim() })
    accountNotice.value = action === 'suspend' ? 'Akun ditangguhkan dan pemiliknya diberi tahu lewat email.' : 'Akun diaktifkan kembali dan pemiliknya diberi tahu lewat email.'
    reasonText.value = ''
    await lookupAccount(searchedEmail.value)
    await loadAudit()
  } catch (e) {
    accountError.value = accountFailure(e, action === 'suspend' ? 'Gagal menangguhkan akun.' : 'Gagal mengaktifkan akun.')
  } finally {
    accountBusy.value = false
  }
}

function showPending() {
  if (listStatus.value !== 'pending') openList('pending')
}

onMounted(() => {
  load()
  loadAudit()
})

const TIERS = [
  ['free', 'Standard'],
  ['middle', 'Middle'],
  ['high', 'High'],
]
const TX = [
  ['paid', 'Dibayar'],
  ['pending', 'Menunggu'],
  ['failed', 'Gagal'],
  ['expired', 'Kedaluwarsa'],
  ['cancelled', 'Dibatalkan'],
]
const PLANS = [
  ['middle', 'Paket Middle'],
  ['high', 'Paket High'],
  ['pay_per_check', 'Analisis tambahan'],
]
const DOCS = [
  ['done', 'Selesai'],
  ['analyzing', 'Dianalisis'],
  ['queued', 'Antre'],
  ['uploaded', 'Terunggah'],
  ['failed', 'Gagal'],
  ['not_novel', 'Bukan novel'],
]
const JOBS = [
  ['done', 'Selesai'],
  ['partial', 'Sebagian'],
  ['failed', 'Gagal'],
]

const cards = computed(() => {
  const d = data.value
  const p = period.value
  const running = p.mode === 'last30'
  const quotaLabel = running ? 'Mentok kuota bulan ini' : p.mode === 'month' ? `Mentok kuota ${p.label}` : 'Mentok kuota'
  return [
    {
      label: 'Total akun pengguna',
      value: d.users.total,
      note: `${d.users.inactive} tidak aktif${d.users.deleted ? `, ${d.users.deleted} akun dihapus` : ''}${running ? '' : `, ${d.users.registered ?? 0} pendaftar ${p.label}`}`,
    },
    {
      label: running ? 'Pendapatan bulan ini' : `Pendapatan ${p.label}`,
      value: rupiah(running ? d.revenue.paid_this_month : d.revenue.paid_in_period ?? 0),
      note: `Total ${rupiah(d.revenue.paid_total)}`,
    },
    { label: 'Total e-book', value: d.documents.total, note: `${d.documents.by_status.failed} gagal dianalisis` },
    { label: quotaLabel, value: d.quota.at_limit ?? '-', note: p.mode === 'year' ? 'Pilih satu bulan' : 'Standard dan Middle' },
  ]
})

const dayLabel = (iso) =>
  new Date(iso + 'T00:00:00').toLocaleDateString('id-ID', period.value.granularity === 'month' ? { month: 'short', year: 'numeric' } : { day: 'numeric', month: 'short' })
const shortLabel = (iso) =>
  new Date(iso + 'T00:00:00').toLocaleDateString('id-ID', period.value.granularity === 'month' ? { month: 'short' } : { day: 'numeric', month: 'short' })

function compactMoney(n) {
  if (n >= 1_000_000) return `Rp ${(n / 1_000_000).toLocaleString('id-ID', { maximumFractionDigits: 1 })} jt`
  if (n >= 1_000) return `Rp ${Math.round(n / 1_000)} rb`
  return `Rp ${n}`
}

function yTicks(max, money, axisFormat) {
  const values = !money && max <= 4 ? Array.from({ length: max + 1 }, (_, i) => i) : [0, money ? max / 2 : Math.round(max / 2), max]
  return values.map((v) => ({ value: v, pct: (v / max) * 100, text: axisFormat(v) }))
}

function xTicks(bars) {
  const n = bars.length
  const step = period.value.granularity === 'month' ? 1 : Math.ceil(n / 6)
  const indexes = []
  for (let i = 0; i < n; i += step) indexes.push(i)
  if (n - 1 - indexes[indexes.length - 1] >= step / 2) indexes.push(n - 1)
  return indexes.map((i) => ({ left: ((i + 0.5) / n) * 100, text: i === 0 ? dayLabel(bars[i].date) : shortLabel(bars[i].date) }))
}

function chart(series, key, label, format, axisFormat, unit, money = false) {
  const total = series.reduce((sum, d) => sum + d[key], 0)
  const max = Math.max(1, ...series.map((d) => d[key]))
  const bars = series.map((d) => ({ date: d.date, value: d[key], text: format(d[key]), pct: Math.round((d[key] / max) * 100) }))
  const per = period.value.granularity === 'month' ? 'bulan' : 'hari'
  const ticks = yTicks(max, money, axisFormat)
  return {
    label,
    total: format(total),
    aria: `${label} ${period.value.label}: total ${format(total)}`,
    caption: `${unit} per ${per}`,
    showValues: !money,
    ticks,
    axisWidth: Math.max(...ticks.map((t) => t.text.length)) + 1,
    xticks: xTicks(bars),
    bars,
  }
}

const charts = computed(() => [
  chart(data.value.users.signups, 'count', 'Pendaftar', (n) => String(n), (n) => String(n), 'Jumlah pendaftar baru'),
  chart(data.value.revenue.per_day, 'amount', 'Pendapatan', rupiah, compactMoney, 'Uang masuk (Rp)', true),
  chart(data.value.documents.uploads, 'count', 'Unggahan', (n) => String(n), (n) => String(n), 'Jumlah e-book diunggah'),
])
</script>

<template>
  <div class="container-page space-y-8 py-10">
    <section class="flex flex-wrap items-end justify-between gap-3">
      <div class="space-y-2">
        <p class="eyebrow">Admin</p>
        <h1 class="text-3xl leading-tight font-semibold sm:text-4xl">Pantauan sistem</h1>
        <p class="max-w-2xl text-sm text-muted">Ringkasan berupa angka. Data pembeli hanya tampil pada daftar pesanan dan pemeriksaan pembayaran, dan akun hanya bisa dicari lewat alamat yang persis dengan hasil tersamarkan; isi e-book dan hasil analisis per orang tidak pernah ditampilkan.</p>
      </div>
      <button v-if="data" class="btn btn-outline btn-sm" :disabled="loading" @click="load()">
        <Icon icon="lucide:refresh-cw" class="size-4" :class="{ 'animate-spin': loading }" />
        Muat ulang
      </button>
    </section>

    <div v-if="loading && !data" class="flex items-center justify-center gap-2 py-24 text-muted">
      <Icon icon="lucide:loader-circle" class="size-5 animate-spin" />
      Memuat…
    </div>

    <section v-else-if="forbidden" class="card grid place-items-center gap-3 px-6 py-16 text-center">
      <Icon icon="lucide:shield-alert" class="size-10 text-lavender" />
      <p class="font-display text-lg text-navy">Halaman ini khusus admin.</p>
    </section>

    <p v-else-if="failed && !data" role="alert" class="flex items-start gap-2 rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">
      <Icon icon="lucide:circle-alert" class="mt-0.5 size-4 shrink-0" />
      Gagal mengambil data admin.
    </p>

    <template v-else-if="data">
      <section class="card flex flex-wrap items-end gap-4 p-5" aria-label="Periode">
        <div class="space-y-1.5">
          <label for="periode-tahun" class="text-sm font-semibold text-navy">Tahun</label>
          <div class="relative min-w-48">
            <select id="periode-tahun" v-model="yearChoice" class="input appearance-none !pl-3 !pr-10" :disabled="loading" @change="changeYear">
              <option value="">30 hari terakhir</option>
              <option v-for="y in period.available_years" :key="y" :value="String(y)">{{ y }}</option>
            </select>
            <Icon icon="lucide:chevron-down" class="pointer-events-none absolute top-1/2 right-3.5 size-4 -translate-y-1/2 text-muted" />
          </div>
        </div>
        <div class="space-y-1.5">
          <label for="periode-bulan" class="text-sm font-semibold text-navy">Bulan</label>
          <div class="relative min-w-44">
            <select id="periode-bulan" v-model="monthChoice" class="input appearance-none !pl-3 !pr-10" :disabled="loading || !yearChoice" @change="load()">
              <option value="">Semua bulan</option>
              <option v-for="(name, i) in MONTHS" :key="name" :value="String(i + 1)">{{ name }}</option>
            </select>
            <Icon icon="lucide:chevron-down" class="pointer-events-none absolute top-1/2 right-3.5 size-4 -translate-y-1/2 text-muted" />
          </div>
        </div>
        <label class="flex items-center gap-2 pb-2 text-sm text-navy">
          <input v-model="includeAdmin" type="checkbox" data-test="include-admin" class="size-4 accent-navy" :disabled="loading" @change="load()" />
          Sertakan akun admin
        </label>
        <p class="pb-2 text-sm text-muted">Menampilkan: <span class="font-semibold text-navy">{{ period.label }}</span></p>
      </section>

      <p v-if="failed" role="alert" class="flex items-start gap-2 rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">
        <Icon icon="lucide:circle-alert" class="mt-0.5 size-4 shrink-0" />
        Gagal memuat periode yang dipilih.
      </p>

      <section class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Ringkasan">
        <article v-for="(c, i) in cards" :key="c.label" class="card reveal space-y-1 p-5" :style="{ '--i': i }">
          <p class="text-xs font-semibold tracking-wide text-muted uppercase">{{ c.label }}</p>
          <p class="font-display text-3xl font-semibold text-navy">{{ c.value }}</p>
          <p class="text-xs text-muted">{{ c.note }}</p>
        </article>
      </section>

      <section class="card space-y-3 p-5" aria-label="Sebaran paket">
        <h2 class="text-lg font-semibold">Sebaran paket (akun aktif)</h2>
        <ul class="grid gap-3 sm:grid-cols-3">
          <li v-for="[key, label] in TIERS" :key="key" class="rounded-lg bg-paper px-4 py-3">
            <p class="text-sm text-muted">{{ label }}</p>
            <p class="font-display text-2xl font-semibold text-navy">{{ data.users.per_tier[key] }}</p>
          </li>
        </ul>
      </section>

      <section class="grid gap-5 lg:grid-cols-3" :aria-label="`Grafik ${period.label}`">
        <article v-for="c in charts" :key="c.label" class="card space-y-2 p-5">
          <div class="flex items-baseline justify-between gap-2">
            <h2 class="text-lg font-semibold">{{ c.label }}</h2>
            <span class="text-sm font-semibold text-navy">{{ c.total }}</span>
          </div>
          <p data-test="chart-caption" class="text-xs text-muted">{{ c.caption }}</p>
          <div class="mt-5 flex gap-2">
            <div data-test="y-axis" class="relative h-36 shrink-0 text-[10px] text-muted" :style="{ width: c.axisWidth + 'ch' }" aria-hidden="true">
              <span v-for="t in c.ticks" :key="t.pct" data-test="y-label" class="absolute right-0 -translate-y-1/2 whitespace-nowrap" :style="{ bottom: t.pct + '%' }">{{ t.text }}</span>
            </div>
            <div class="min-w-0 flex-1">
              <div class="relative h-36 border-b border-l border-line">
                <div v-for="t in c.ticks" :key="'g' + t.pct" class="absolute inset-x-0 border-t border-dashed border-line/70" :style="{ bottom: t.pct + '%' }" aria-hidden="true"></div>
                <div role="img" :aria-label="c.aria" class="absolute inset-0 flex items-end gap-0.5 px-0.5">
                  <div v-for="b in c.bars" :key="b.date" data-test="bar" class="relative flex-1 rounded-t bg-navy/80" :style="{ height: Math.max(b.value ? 4 : 1, b.pct) + '%', opacity: b.value ? 1 : 0.2 }" :title="`${dayLabel(b.date)}: ${b.text}`">
                    <span v-if="c.showValues && b.value" data-test="bar-value" class="absolute -top-4 left-1/2 -translate-x-1/2 text-[10px] font-semibold text-navy">{{ b.value }}</span>
                  </div>
                </div>
              </div>
              <div class="relative mt-1.5 h-4 text-[10px] text-muted" aria-hidden="true">
                <span v-for="x in c.xticks" :key="x.left" data-test="x-label" class="absolute -translate-x-1/2 whitespace-nowrap" :style="{ left: x.left + '%' }">{{ x.text }}</span>
              </div>
            </div>
          </div>
        </article>
      </section>

      <section class="grid gap-5 lg:grid-cols-2">
        <article class="card space-y-3 p-5">
          <h2 class="text-lg font-semibold">Transaksi</h2>
          <p class="text-xs text-muted">Periode: {{ period.tables_label }}</p>
          <table class="w-full text-sm">
            <tbody class="divide-y divide-line">
              <tr v-for="[key, label] in TX" :key="key">
                <th scope="row" class="py-2 text-left font-normal text-muted">
                  <button type="button" data-test="status-row" class="inline-flex items-center gap-1 underline decoration-dotted underline-offset-4 hover:text-navy" :class="{ 'font-semibold text-navy': listStatus === key }" :aria-expanded="listStatus === key" @click="openList(key)">
                    {{ label }}
                    <Icon :icon="listStatus === key ? 'lucide:chevron-up' : 'lucide:chevron-down'" class="size-3.5" />
                  </button>
                </th>
                <td class="py-2 text-right font-semibold text-navy">{{ data.revenue.by_status[key] }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="data.revenue.needs_check" data-test="needs-check" class="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-amber/20 px-3 py-2.5 text-sm text-navy">
            <span>{{ data.revenue.needs_check }} pesanan menunggu sudah lewat batas waktu.</span>
            <button type="button" data-test="needs-check-open" class="btn btn-quiet btn-sm" @click="showPending">Lihat daftar</button>
          </p>
          <div v-if="listStatus" data-test="payment-list" class="space-y-3 border-t border-line pt-3">
            <div class="flex items-center justify-between gap-2">
              <h3 class="text-sm font-semibold text-navy">Pesanan {{ statusLabel }} ({{ list ? list.total : '…' }})</h3>
              <button type="button" class="btn btn-quiet btn-sm" @click="closeList">Tutup</button>
            </div>
            <p v-if="listBusy" class="text-sm text-muted">Memuat…</p>
            <p v-else-if="listError" role="alert" data-test="list-error" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ listError }}</p>
            <p v-else-if="list && !list.items.length" class="text-sm text-muted">Tidak ada pesanan.</p>
            <ul v-else-if="list" class="divide-y divide-line text-sm">
              <li v-for="r in list.items" :key="r.order_id" data-test="payment-row" class="space-y-1 py-3">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <span class="font-mono text-xs font-semibold break-all text-navy">{{ r.order_id }}</span>
                  <span class="font-semibold text-navy">{{ rupiah(r.amount) }}</span>
                </div>
                <p class="text-muted">{{ txItem(r) }} · {{ r.method ?? 'Metode belum dipilih' }} · {{ formatDateTime(r.created_at) }}</p>
                <p v-if="r.buyer_deleted_at" data-test="buyer-deleted" class="text-navy">Akun terhapus <span class="text-muted">· dihapus {{ formatDateTime(r.buyer_deleted_at) }}</span></p>
                <p v-else class="text-navy">{{ r.buyer_name }} <span class="text-muted">· {{ r.buyer_email }}</span></p>
                <p v-if="r.overdue" data-test="overdue" class="text-xs font-semibold text-danger">Lewat batas waktu, menunggu {{ waitingText(r.waiting_minutes) }}</p>
                <p v-else-if="r.waiting_minutes !== null" class="text-xs text-muted">Menunggu {{ waitingText(r.waiting_minutes) }}</p>
                <button type="button" data-test="inspect-row" class="btn btn-quiet btn-sm" @click="inspectRow(r.order_id)">Periksa</button>
              </li>
            </ul>
            <p v-if="list && list.total > list.items.length" data-test="list-more" class="text-xs text-muted">Menampilkan {{ list.items.length }} dari {{ list.total }} pesanan terbaru.</p>
          </div>
          <h3 class="pt-2 text-sm font-semibold text-navy">Pendapatan menurut jenis</h3>
          <table class="w-full text-sm">
            <tbody class="divide-y divide-line">
              <tr v-for="[key, label] in PLANS" :key="key">
                <th scope="row" class="py-2 text-left font-normal text-muted">{{ label }}</th>
                <td class="py-2 text-right text-muted">{{ data.revenue.by_plan[key].count }}x</td>
                <td class="py-2 text-right font-semibold text-navy">{{ rupiah(data.revenue.by_plan[key].amount) }}</td>
              </tr>
            </tbody>
          </table>
        </article>

        <article class="card space-y-3 p-5">
          <h2 class="text-lg font-semibold">E-book</h2>
          <p class="text-xs text-muted">Periode: {{ period.tables_label }}</p>
          <table class="w-full text-sm">
            <tbody class="divide-y divide-line">
              <tr v-for="[key, label] in DOCS" :key="key">
                <th scope="row" class="py-2 text-left font-normal text-muted">{{ label }}</th>
                <td class="py-2 text-right font-semibold text-navy">{{ data.documents.by_status[key] }}</td>
              </tr>
            </tbody>
          </table>
          <div class="grid gap-3 pt-2 sm:grid-cols-2">
            <div v-for="[group, title] in [['summary', 'Rangkuman'], ['characters', 'Tokoh dan relasi']]" :key="group" class="rounded-lg bg-paper px-4 py-3 text-sm">
              <p class="font-semibold text-navy">{{ title }}</p>
              <p v-for="[key, label] in JOBS" :key="key" class="flex justify-between text-muted">
                <span>{{ label }}</span>
                <span>{{ data.documents[group][key] }}</span>
              </p>
            </div>
          </div>
        </article>
      </section>

      <section class="card space-y-4 p-5" aria-label="Periksa pembayaran">
        <div class="space-y-1">
          <h2 class="text-lg font-semibold">Periksa pembayaran</h2>
          <p class="text-sm text-muted">Masukkan nomor pesanan, atau tekan salah satu status di tabel Transaksi untuk melihat daftarnya. Hasilnya memuat data pembeli dan riwayat kejadian pembayaran sebagai bukti.</p>
        </div>
        <form class="flex flex-wrap items-center gap-2" @submit.prevent="runCheck(false)">
          <label for="cek-pesanan" class="sr-only">Nomor pesanan</label>
          <input id="cek-pesanan" v-model.trim="orderInput" type="text" autocomplete="off" placeholder="NAR-..." class="input min-w-0 flex-1 !pl-3" />
          <button type="submit" class="btn btn-primary btn-sm" :disabled="!orderInput || checkBusy">
            <Icon :icon="checkBusy ? 'lucide:loader-circle' : 'lucide:search'" class="size-4" :class="{ 'animate-spin': checkBusy }" />
            Periksa
          </button>
        </form>
        <p v-if="checkError" role="alert" data-test="check-error" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ checkError }}</p>
        <div v-if="check" data-test="check-result" class="space-y-3">
          <div class="grid gap-3 sm:grid-cols-2">
            <div data-test="check-local" class="rounded-lg bg-paper px-4 py-3 text-sm">
              <p class="font-semibold text-navy">Di NARAtive</p>
              <p class="flex justify-between text-muted"><span>Status</span><span class="text-navy">{{ statusText(check.local_status) }}</span></p>
              <p class="flex justify-between text-muted"><span>Nominal</span><span class="text-navy">{{ rupiah(check.local_amount) }}</span></p>
              <p class="flex justify-between text-muted"><span>Metode</span><span class="text-navy">{{ check.local_method ?? '-' }}</span></p>
              <p class="flex justify-between text-muted"><span>Dibuat</span><span class="text-navy">{{ formatDateTime(check.created_at) }}</span></p>
              <p v-if="check.paid_at" class="flex justify-between text-muted"><span>Dibayar</span><span class="text-navy">{{ formatDateTime(check.paid_at) }}</span></p>
            </div>
            <div data-test="check-gateway" class="rounded-lg bg-paper px-4 py-3 text-sm">
              <p class="font-semibold text-navy">Di Midtrans</p>
              <p v-if="!check.gateway.checked" class="text-muted">Tidak diperiksa</p>
              <template v-else>
                <p class="flex justify-between text-muted"><span>Status</span><span class="text-navy">{{ statusText(check.gateway.status) }} ({{ check.gateway.raw_status ?? '-' }})</span></p>
                <p class="flex justify-between text-muted"><span>Nominal</span><span class="text-navy">{{ check.gateway.amount === null ? '-' : rupiah(check.gateway.amount) }}</span></p>
                <p class="flex justify-between text-muted"><span>Metode</span><span class="text-navy">{{ check.gateway.method ?? '-' }}</span></p>
              </template>
            </div>
          </div>
          <p v-if="check.buyer_deleted_at" data-test="check-buyer" class="text-sm text-navy">Pembeli: <span class="font-semibold">Akun terhapus</span> <span class="text-muted">· dihapus {{ formatDateTime(check.buyer_deleted_at) }}</span></p>
          <p v-else data-test="check-buyer" class="text-sm text-navy">Pembeli: <span class="font-semibold">{{ check.buyer_name }}</span> <span class="text-muted">· {{ check.buyer_email }}</span></p>
          <p data-test="check-message" role="status" class="text-sm text-navy">{{ check.message }}</p>
          <div data-test="check-events" class="space-y-2">
            <h3 class="text-sm font-semibold text-navy">Riwayat kejadian</h3>
            <p v-if="!check.events.length" class="text-sm text-muted">Belum ada kejadian tercatat.</p>
            <ol v-else class="space-y-2 text-sm">
              <li v-for="(e, i) in check.events" :key="i" data-test="check-event" class="rounded-lg bg-paper px-3 py-2">
                <p class="flex flex-wrap items-center justify-between gap-2">
                  <span class="font-semibold text-navy">{{ EVENT_SOURCE[e.source] ?? e.source }}<span v-if="e.by_admin" data-test="by-admin" class="chip ml-2 bg-amber/35 text-navy">admin</span></span>
                  <span class="text-xs text-muted">{{ formatDateTime(e.at) }}</span>
                </p>
                <p class="text-navy">{{ e.note }}</p>
                <p v-if="e.gateway_status || e.amount !== null || e.method" class="text-xs text-muted">
                  Midtrans: {{ e.gateway_status ?? '-' }}<template v-if="e.amount !== null"> · {{ rupiah(e.amount) }}</template><template v-if="e.method"> · {{ e.method }}</template>
                </p>
              </li>
            </ol>
          </div>
          <button v-if="check.can_sync" type="button" data-test="sync" class="btn btn-accent btn-sm" :disabled="checkBusy" @click="runCheck(true)">
            <Icon icon="lucide:refresh-cw" class="size-4" />
            Sinkronkan
          </button>
        </div>
      </section>

      <section class="card space-y-4 p-5" aria-label="Kelola akun">
        <div class="space-y-1">
          <h2 class="text-lg font-semibold">Kelola akun</h2>
          <p class="text-sm text-muted">Cari akun dengan alamat yang persis. Hasilnya disamarkan dan tidak ada daftar akun. Setiap penangguhan atau pengaktifan kembali butuh alasan dan tercatat di log.</p>
        </div>
        <form class="flex flex-wrap items-center gap-2" data-test="account-form" @submit.prevent="findAccount">
          <label for="cari-akun" class="sr-only">Alamat akun</label>
          <input id="cari-akun" v-model="accountEmail" type="text" autocomplete="off" placeholder="Alamat akun yang persis" class="input min-w-0 flex-1 !pl-3" />
          <button type="submit" data-test="account-search" class="btn btn-primary btn-sm" :disabled="!accountEmail.trim() || accountBusy">
            <Icon :icon="accountBusy ? 'lucide:loader-circle' : 'lucide:search'" class="size-4" :class="{ 'animate-spin': accountBusy }" />
            Cari
          </button>
        </form>
        <p v-if="accountError" role="alert" data-test="account-error" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ accountError }}</p>
        <p v-if="accountNotice" role="status" data-test="account-notice" class="rounded-lg bg-sand px-3 py-2.5 text-sm text-navy">{{ accountNotice }}</p>
        <div v-if="account" data-test="account-result" class="space-y-3 rounded-lg bg-paper px-4 py-3 text-sm">
          <p class="flex justify-between gap-3 text-muted"><span>Email</span><span data-test="account-masked-email" class="text-navy">{{ account.masked_email }}</span></p>
          <p class="flex justify-between gap-3 text-muted"><span>Nama</span><span data-test="account-masked-name" class="text-navy">{{ account.masked_name }}</span></p>
          <p class="flex justify-between gap-3 text-muted"><span>Paket</span><span class="text-navy">{{ tierName(account.tier) }}</span></p>
          <p class="flex justify-between gap-3 text-muted"><span>Bergabung</span><span class="text-navy">{{ formatDateTime(account.created_at) }}</span></p>
          <p class="flex items-center justify-between gap-3 text-muted">
            <span>Status</span>
            <span data-test="account-status" class="chip" :class="account.status === 'active' ? 'bg-sand text-navy' : 'bg-danger/10 text-danger'">{{ ACCOUNT_STATUS[account.status] }}</span>
          </p>
          <p v-if="account.last_action" data-test="account-last" class="text-muted">
            Tindakan terakhir: <span class="text-navy">{{ ACTION_LABEL[account.last_action.action] }}</span> · {{ formatDateTime(account.last_action.at) }}<template v-if="account.last_action.reason"> · {{ account.last_action.reason }}</template>
          </p>
          <p v-if="account.role === 'admin'" data-test="account-admin" class="text-navy">Akun admin tidak bisa ditangguhkan.</p>
          <div v-else class="space-y-2">
            <label for="alasan-akun" class="font-semibold text-navy">Alasan {{ account.status === 'active' ? '(wajib, minimal 5 karakter)' : '(opsional)' }}</label>
            <textarea id="alasan-akun" v-model="reasonText" rows="2" maxlength="255" class="input !pl-3" placeholder="Jelaskan alasannya; pemilik akun menerima alasan ini."></textarea>
            <button v-if="account.status === 'active'" type="button" data-test="suspend" class="btn btn-sm bg-danger text-white hover:brightness-95" :disabled="!canSuspend || accountBusy" @click="changeAccount('suspend')">
              <Icon icon="lucide:user-x" class="size-4" />
              Tangguhkan akun
            </button>
            <button v-else type="button" data-test="reactivate" class="btn btn-accent btn-sm" :disabled="accountBusy" @click="changeAccount('reactivate')">
              <Icon icon="lucide:user-check" class="size-4" />
              Aktifkan kembali
            </button>
          </div>
        </div>
        <div data-test="audit-log" class="space-y-2">
          <h3 class="text-sm font-semibold text-navy">Log tindakan admin</h3>
          <p v-if="!audit.length" class="text-sm text-muted">Belum ada tindakan.</p>
          <ol v-else class="space-y-2 text-sm">
            <li v-for="(a, i) in audit" :key="i" data-test="audit-row" class="rounded-lg bg-paper px-3 py-2">
              <p class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-semibold text-navy">{{ ACTION_LABEL[a.action] ?? a.action }} · {{ a.masked_email || 'akun dihapus' }}</span>
                <span class="text-xs text-muted">{{ formatDateTime(a.at) }}</span>
              </p>
              <p class="text-xs text-muted">oleh {{ a.admin_name || 'admin' }}<template v-if="a.reason"> · {{ a.reason }}</template></p>
            </li>
          </ol>
        </div>
      </section>

      <section class="card space-y-3 p-5" aria-label="Alasan gagal">
        <h2 class="text-lg font-semibold">Alasan e-book gagal dianalisis</h2>
        <p v-if="!data.documents.failure_reasons.length" class="text-sm text-muted">Belum ada e-book yang gagal.</p>
        <ul v-else class="divide-y divide-line text-sm">
          <li v-for="r in data.documents.failure_reasons" :key="r.reason" class="flex items-center justify-between gap-3 py-2">
            <span class="min-w-0 text-navy">{{ r.reason }}</span>
            <span class="font-semibold text-navy">{{ r.count }}</span>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
