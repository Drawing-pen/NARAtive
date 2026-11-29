<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api, { errorMessage } from '@/lib/api'
import { auth, changePassword, deleteAccount, refreshUser, renameAccount } from '@/lib/auth'
import { TIERS, TX_STATUS, formatDate, formatDateTime, rupiah, txItem } from '@/lib/content'
import FieldError from '@/components/FieldError.vue'
import PasswordField from '@/components/PasswordField.vue'
import TierChip from '@/components/TierChip.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { summarize } from '@/lib/quota'
import { describedBy, useFieldErrors } from '@/lib/validation'

const route = useRoute()
const router = useRouter()

const overview = ref(null)
const transactions = ref([])
const loading = ref(true)
const error = ref('')

const paid = computed(() => overview.value?.paid_tier ?? 'free')
const usage = computed(() => overview.value?.usage)
const quota = computed(() => summarize(usage.value))
const quotaPct = computed(() => (usage.value?.monthly_limit ? Math.min(100, (usage.value.used / usage.value.monthly_limit) * 100) : 0))
const pendingCount = computed(() => transactions.value.filter((t) => t.status === 'pending').length)
const checking = ref('')
const checkNote = ref('')

const checkable = (t) => t.provider === 'midtrans' && t.status !== 'paid'

async function checkPayment(t) {
  if (checking.value) return
  checking.value = t.order_id
  checkNote.value = ''
  try {
    const { data } = await api.post(`/billing/transactions/${t.order_id}/check`)
    transactions.value = transactions.value.map((row) => (row.order_id === data.order_id ? data : row))
    if (data.status === 'paid') {
      checkNote.value = 'Pembayaran tercatat berhasil.'
      refreshUser()
      api.get('/billing/overview').then((r) => (overview.value = r.data)).catch(() => {})
    } else {
      checkNote.value = `Belum ada pembayaran yang terdeteksi untuk pesanan ini. Jika uangmu sudah terpotong, hubungi admin dengan nomor pesanan ${t.order_id}.`
    }
  } catch {
    checkNote.value = 'Gagal memeriksa status. Coba lagi.'
  } finally {
    checking.value = ''
  }
}
const planEnds = computed(() => {
  if (paid.value === 'free') return 'Gratis, tanpa masa berlaku'
  return overview.value?.tier_expires_at ? `Aktif sampai ${formatDate(overview.value.tier_expires_at)}` : 'Tanpa batas waktu'
})

async function load() {
  try {
    const [o, t] = await Promise.all([api.get('/billing/overview'), api.get('/billing/transactions')])
    overview.value = o.data
    transactions.value = t.data
    error.value = ''
  } catch (e) {
    error.value = errorMessage(e, 'Gagal memuat profil. Muat ulang halaman.')
  } finally {
    loading.value = false
  }
}

const editingName = ref(false)
const nameDraft = ref('')
const nameBusy = ref(false)
const nameError = ref('')

function startRename() {
  nameDraft.value = auth.user?.name ?? ''
  nameError.value = ''
  editingName.value = true
}

async function saveName() {
  const name = nameDraft.value.trim()
  if (!name) {
    nameError.value = 'Nama tidak boleh kosong.'
    return
  }
  nameBusy.value = true
  nameError.value = ''
  try {
    await renameAccount(name)
    editingName.value = false
  } catch (e) {
    nameError.value = errorMessage(e, 'Gagal menyimpan nama. Coba lagi.')
  } finally {
    nameBusy.value = false
  }
}

const current = ref('')
const next = ref('')
const again = ref('')
const passwordBusy = ref(false)
const passwordError = ref('')
const passwordDone = ref(false)
const { errors: passwordErrors, set: setPasswordErrors, clear: clearPasswordError } = useFieldErrors(['sandi-lama', 'sandi-baru', 'sandi-ulang'])

async function savePassword() {
  passwordDone.value = false
  passwordError.value = ''
  const found = {}
  if (!current.value) found['sandi-lama'] = 'Kata sandi saat ini wajib diisi.'
  if (!next.value) found['sandi-baru'] = 'Kata sandi baru wajib diisi.'
  else if (next.value.length < 8) found['sandi-baru'] = 'Kata sandi baru minimal 8 karakter.'
  if (!again.value) found['sandi-ulang'] = 'Ulangi kata sandi baru.'
  else if (next.value !== again.value) found['sandi-ulang'] = 'Konfirmasi kata sandi baru tidak sama.'
  if (!setPasswordErrors(found)) return
  passwordBusy.value = true
  try {
    await changePassword(current.value, next.value)
    current.value = next.value = again.value = ''
    passwordDone.value = true
  } catch (e) {
    passwordError.value = errorMessage(e, 'Gagal mengganti kata sandi. Coba lagi.')
  } finally {
    passwordBusy.value = false
  }
}

const confirmingDelete = ref(false)
const deletePassword = ref('')
const deleteBusy = ref(false)
const deleteError = ref('')
const { errors: deleteErrors, set: setDeleteErrors, clear: clearDeleteError } = useFieldErrors(['paham-hangus', 'sandi-hapus'])
const understand = ref(false)
const planActive = computed(() => (overview.value?.paid_tier ?? 'free') !== 'free' && Boolean(overview.value?.tier_expires_at))
const planLabel = computed(() => TIERS[overview.value?.paid_tier]?.label ?? '')
const planUntil = computed(() => (overview.value?.tier_expires_at ? formatDate(overview.value.tier_expires_at) : ''))

async function removeAccount() {
  deleteError.value = ''
  const found = {}
  if (planActive.value && !understand.value) found['paham-hangus'] = 'Centang dulu bahwa kamu paham paketmu hangus.'
  if (!deletePassword.value) found['sandi-hapus'] = 'Masukkan kata sandimu untuk menghapus akun.'
  if (!setDeleteErrors(found)) return
  deleteBusy.value = true
  try {
    await deleteAccount(deletePassword.value)
    router.replace({ name: 'home' })
  } catch (e) {
    deleteError.value = errorMessage(e, 'Gagal menghapus akun. Coba lagi.')
  } finally {
    deleteBusy.value = false
  }
}

onMounted(async () => {
  await Promise.all([load(), refreshUser()])
  if (route.hash === '#riwayat') {
    await nextTick()
    document.getElementById('riwayat')?.scrollIntoView({ behavior: 'smooth' })
  }
})
</script>

<template>
  <div class="container-page space-y-8 py-12">
    <header class="flex items-center gap-4">
      <UserAvatar :name="auth.user?.name" size="lg" />
      <div class="min-w-0 space-y-1">
        <p class="eyebrow">Profil</p>
        <h1 class="truncate text-4xl font-semibold sm:text-5xl">{{ auth.user?.name || 'Akunmu' }}</h1>
      </div>
    </header>

    <p v-if="error" role="alert" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ error }}</p>

    <div v-if="loading" class="flex items-center justify-center gap-2 py-16 text-muted">
      <Icon icon="lucide:loader-circle" class="size-5 animate-spin" />
      Memuat…
    </div>

    <template v-else>
      <section class="grid gap-6 lg:grid-cols-2" aria-label="Akun dan pemakaian">
        <article class="card space-y-5 p-7">
          <h2 class="text-xl font-semibold">Informasi akun</h2>
          <dl class="space-y-4 text-sm">
            <div class="space-y-1.5">
              <dt class="eyebrow">Nama</dt>
              <dd v-if="!editingName" class="flex items-center gap-2">
                <span class="min-w-0 truncate text-base font-semibold text-navy" data-test="name">{{ auth.user?.name }}</span>
                <button type="button" class="btn btn-quiet btn-sm !px-2.5" title="Ubah nama" aria-label="Ubah nama" @click="startRename">
                  <Icon icon="lucide:pencil" class="size-4" />
                </button>
              </dd>
              <dd v-else class="space-y-2">
                <form class="flex flex-wrap gap-2" @submit.prevent="saveName">
                  <input v-model="nameDraft" class="input min-w-0 flex-1" type="text" maxlength="50" aria-label="Nama" autocomplete="name" />
                  <button type="submit" class="btn btn-primary btn-sm" :disabled="nameBusy">Simpan</button>
                  <button type="button" class="btn btn-quiet btn-sm" :disabled="nameBusy" @click="editingName = false">Batal</button>
                </form>
                <p v-if="nameError" role="alert" class="text-xs text-danger">{{ nameError }}</p>
              </dd>
            </div>
            <div class="space-y-1.5">
              <dt class="eyebrow">Email</dt>
              <dd class="text-base text-navy" data-test="email">{{ auth.user?.email }}</dd>
            </div>
            <div class="space-y-1.5">
              <dt class="eyebrow">Bergabung sejak</dt>
              <dd class="text-base text-navy">{{ auth.user?.created_at ? formatDate(auth.user.created_at) : '-' }}</dd>
            </div>
            <div class="space-y-1.5">
              <dt class="eyebrow">Paket</dt>
              <dd class="flex flex-wrap items-center gap-2">
                <TierChip :tier="paid === 'free' ? 'standard' : paid" />
                <span class="text-muted" data-test="plan-ends">{{ planEnds }}</span>
                <RouterLink :to="{ name: 'plans' }" class="text-sm font-semibold text-navy underline decoration-amber decoration-2 underline-offset-4">Ubah paket</RouterLink>
              </dd>
            </div>
          </dl>
        </article>

        <article v-if="usage" class="card space-y-5 p-7" data-test="usage">
          <h2 class="text-xl font-semibold">Pemakaian</h2>
          <div class="space-y-2">
            <div class="flex items-baseline justify-between gap-3">
              <p class="eyebrow">Sisa analisis bulan ini</p>
              <p class="text-sm font-semibold tabular-nums" :class="quota.state === 'out' ? 'text-danger' : 'text-navy'" data-test="remaining-total">
                <template v-if="quota.unlimited">Tanpa batas</template><template v-else>{{ quota.total }}</template>
              </p>
            </div>
            <div v-if="!quota.unlimited" class="h-2 overflow-hidden rounded-full bg-sand" role="progressbar" :aria-valuenow="usage.used" aria-valuemin="0" :aria-valuemax="usage.monthly_limit">
              <div class="h-full rounded-full" :class="quota.state === 'out' ? 'bg-danger' : 'bg-navy'" :style="{ width: `${quotaPct}%` }" />
            </div>
            <p v-if="!quota.unlimited" class="text-xs text-muted" data-test="remaining-breakdown">
              {{ quota.monthlyRemaining }} dari paket<template v-if="quota.extra > 0"> + <span data-test="extra">{{ quota.extra }}</span> analisis tambahan</template>
              · terpakai {{ usage.used }} dari {{ usage.monthly_limit }} · direset {{ formatDate(usage.resets_at) }}
            </p>
            <p v-else class="text-xs text-muted">{{ usage.used }} analisis terpakai bulan ini (tanpa batas)</p>
          </div>
          <dl class="grid grid-cols-2 gap-4 text-sm">
            <div class="space-y-1">
              <dt class="eyebrow">E-book aktif</dt>
              <dd class="text-base font-semibold text-navy tabular-nums" data-test="books">{{ usage.active_books }}<template v-if="usage.max_active !== null"> / {{ usage.max_active }}</template></dd>
            </div>
            <div class="col-span-2 space-y-1">
              <dt class="eyebrow">Batas halaman per unggahan</dt>
              <dd class="text-base text-navy">{{ usage.max_pages !== null ? `${usage.max_pages} halaman` : 'Tanpa batas' }}</dd>
            </div>
          </dl>
        </article>
      </section>

      <article id="riwayat" class="card space-y-4 p-7">
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <span class="grid size-11 place-items-center text-navy"><Icon icon="lucide:receipt" class="size-6" /></span>
            <h2 class="text-xl font-semibold">Riwayat pembayaran</h2>
          </div>
          <span v-if="pendingCount" class="chip bg-amber/35 text-navy">{{ pendingCount }} menunggu</span>
        </div>

        <div v-if="!transactions.length" class="grid place-items-center gap-2 rounded-xl border border-dashed border-line px-4 py-6 text-center" data-test="no-history">
          <Icon icon="lucide:inbox" class="size-7 text-lavender" />
          <p class="text-sm text-muted">Belum ada riwayat pembayaran. Riwayat upgrade dan pembelian analisis akan tampil di sini.</p>
        </div>
        <ul v-else class="divide-y divide-line">
          <li v-for="t in transactions" :key="t.order_id" class="flex flex-wrap items-center gap-x-4 gap-y-2 py-3" data-test="transaction">
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-semibold text-navy">{{ txItem(t) }}</p>
              <p class="text-xs text-muted">{{ formatDate(t.created_at) }} · {{ t.order_id }}</p>
              <p v-if="t.status === 'pending' && t.expires_at" data-test="pay-before" class="text-xs font-semibold text-navy">Bayar sebelum {{ formatDateTime(t.expires_at) }}</p>
              <p v-else-if="t.status === 'expired'" data-test="expired-note" class="text-xs text-muted">Batas waktu bayar terlewati. Buat pesanan baru bila masih ingin membeli.</p>
            </div>
            <span class="text-sm font-semibold text-navy tabular-nums">{{ rupiah(t.amount) }}</span>
            <span class="chip" :class="TX_STATUS[t.status].cls"><Icon :icon="TX_STATUS[t.status].icon" class="size-3" />{{ TX_STATUS[t.status].label }}</span>
            <RouterLink v-if="t.status === 'paid'" :to="{ name: 'invoice', params: { orderId: t.order_id } }" class="btn btn-outline btn-sm">
              <Icon icon="lucide:file-text" class="size-4" />
              Lihat invoice
            </RouterLink>
            <button v-if="t.status === 'pending'" type="button" class="btn btn-accent btn-sm" @click="router.push({ name: 'order', params: { orderId: t.order_id } })">Lanjutkan bayar</button>
            <button v-if="checkable(t)" type="button" class="btn btn-quiet btn-sm" :disabled="!!checking" @click="checkPayment(t)">
              <Icon :icon="checking === t.order_id ? 'lucide:loader-circle' : 'lucide:refresh-cw'" class="size-4" :class="{ 'animate-spin': checking === t.order_id }" />
              Periksa status
            </button>
          </li>
        </ul>
        <p v-if="checkNote" role="status" data-test="check-note" class="rounded-lg bg-paper px-3 py-2.5 text-sm text-navy">{{ checkNote }}</p>
      </article>

      <section class="grid gap-6 lg:grid-cols-2" aria-label="Keamanan">
        <form class="card space-y-4 p-7" novalidate @submit.prevent="savePassword">
          <h2 class="text-xl font-semibold">Ganti kata sandi</h2>
          <PasswordField id="sandi-lama" v-model="current" label="Kata sandi saat ini" autocomplete="current-password" :error="passwordErrors['sandi-lama']" @edit="clearPasswordError('sandi-lama')" />
          <PasswordField id="sandi-baru" v-model="next" label="Kata sandi baru" autocomplete="new-password" placeholder="Minimal 8 karakter" :error="passwordErrors['sandi-baru']" @edit="clearPasswordError('sandi-baru')" />
          <PasswordField id="sandi-ulang" v-model="again" label="Ulangi kata sandi baru" autocomplete="new-password" :error="passwordErrors['sandi-ulang']" @edit="clearPasswordError('sandi-ulang')" />
          <p v-if="passwordError" role="alert" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ passwordError }}</p>
          <p v-if="passwordDone" role="status" class="rounded-lg bg-lavender/20 px-3 py-2.5 text-sm text-navy">Kata sandi berhasil diganti.</p>
          <button type="submit" class="btn btn-primary" :disabled="passwordBusy">
            <Icon v-if="passwordBusy" icon="lucide:loader-circle" class="size-4 animate-spin" />
            Simpan kata sandi
          </button>
        </form>

        <article class="card space-y-4 border-danger/40 p-7">
          <h2 class="text-xl font-semibold text-danger">Hapus akun</h2>
          <p class="text-sm text-muted">
            Akun, semua e-book beserta hasil analisisnya, koleksi, dan riwayat pembayaran dihapus permanen dan tidak bisa dikembalikan.
            Paket berbayar yang masih berlaku ikut hangus tanpa pengembalian dana.
          </p>
          <button v-if="!confirmingDelete" type="button" class="btn btn-outline btn-sm !border-danger !text-danger" @click="confirmingDelete = true">
            <Icon icon="lucide:trash-2" class="size-4" />
            Hapus akun saya
          </button>
          <form v-else class="space-y-3" @submit.prevent="removeAccount">
            <div v-if="planActive" data-test="plan-warning" class="space-y-2 rounded-xl border border-amber bg-amber/15 p-4 text-sm text-navy" role="alert">
              <p class="flex items-start gap-2 font-semibold"><Icon icon="lucide:triangle-alert" class="mt-0.5 size-4 shrink-0" />Paketmu masih aktif</p>
              <p>Paket {{ planLabel }} aktif sampai {{ planUntil }} dan akan hangus tanpa pengembalian dana bila akunmu dihapus.</p>
              <label class="flex cursor-pointer items-start gap-2">
                <input id="paham-hangus" v-model="understand" type="checkbox" data-test="understand" class="mt-0.5 size-4 accent-navy" :aria-invalid="Boolean(deleteErrors['paham-hangus'])" @change="clearDeleteError('paham-hangus')" />
                <span>Saya paham paketku hangus.</span>
              </label>
              <FieldError field="paham-hangus" :message="deleteErrors['paham-hangus']" />
            </div>
            <PasswordField id="sandi-hapus" v-model="deletePassword" label="Masukkan kata sandi untuk konfirmasi" autocomplete="current-password" :error="deleteErrors['sandi-hapus']" @edit="clearDeleteError('sandi-hapus')" />
            <p v-if="deleteError" role="alert" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ deleteError }}</p>
            <div class="flex flex-wrap gap-2">
              <button type="submit" class="btn btn-primary btn-sm !bg-danger" :disabled="deleteBusy">Hapus permanen</button>
              <button type="button" class="btn btn-quiet btn-sm" :disabled="deleteBusy" @click="confirmingDelete = false; deletePassword = ''; deleteError = ''; understand = false; clearDeleteError()">Batal</button>
            </div>
          </form>
        </article>
      </section>
    </template>
  </div>
</template>
