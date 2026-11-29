<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/lib/api'
import { hasTier } from '@/lib/auth'
import { formatDateTime } from '@/lib/content'
import TierLock from '@/components/TierLock.vue'

const props = defineProps({ id: { type: String, required: true } })

const locked = computed(() => !hasTier('high'))
const missing = ref(false)
const summary = ref(null)
const summaryError = ref('')
const actionError = ref('')
const starting = ref(false)
let timer = null

async function loadSummary(silent = false) {
  try {
    summary.value = (await api.get(`/collections/${props.id}/whole/summary`)).data
    summaryError.value = ''
  } catch (e) {
    if (e.response?.status === 404) missing.value = true
    else if (!silent) summaryError.value = errorMessage(e, 'Gagal memuat rangkuman gabungan.')
  }
}

async function createSummary() {
  starting.value = true
  actionError.value = ''
  try {
    summary.value = (await api.post(`/collections/${props.id}/whole/summary`)).data
  } catch (e) {
    actionError.value = errorMessage(e, 'Gagal memulai rangkuman gabungan.')
  } finally {
    starting.value = false
  }
}

const missing_parts = computed(() => (summary.value?.parts ?? []).filter((p) => !p.has_summary || p.status !== 'done'))
const running = computed(() => summary.value?.status === 'running')

onMounted(() => {
  if (locked.value) return
  loadSummary()
  timer = setInterval(() => {
    if (running.value) loadSummary(true)
  }, 3000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <div class="container-page space-y-8 py-10">
    <header class="space-y-2">
      <p class="eyebrow">Buku Utuh</p>
      <h1 class="text-3xl leading-tight font-semibold sm:text-4xl">Rangkuman gabungan</h1>
    </header>

    <TierLock
      v-if="locked"
      tier="high"
      title="Buku Utuh khusus High Tier"
      text="Gabungkan hasil analisis semua bagian sebuah seri menjadi satu buku utuh."
    />

    <div v-else-if="missing" data-test="missing" class="card grid place-items-center gap-3 px-6 py-16 text-center">
      <Icon icon="lucide:folder-x" class="size-10 text-lavender" />
      <p class="font-display text-lg text-navy">Seri tidak ditemukan</p>
      <RouterLink :to="{ name: 'library' }" class="btn btn-primary btn-sm">Ke koleksi</RouterLink>
    </div>

  <section v-else class="card space-y-4 p-6" aria-label="Rangkuman Buku Utuh" data-test="summary-section">
      <p v-if="summaryError" role="alert" data-test="summary-error" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">
        {{ summaryError }}
        <button type="button" class="ml-2 font-semibold underline" @click="loadSummary()">Coba lagi</button>
      </p>
      <p v-else-if="!summary" class="flex items-center gap-2 text-sm text-muted">
        <Icon icon="lucide:loader-circle" class="size-4 animate-spin" />
        Memuat rangkuman…
      </p>
      <template v-else>
        <div v-if="!summary.ready" data-test="summary-missing" class="space-y-3 rounded-xl bg-paper p-4 text-sm">
          <p class="text-navy">Rangkuman gabungan disusun dari rangkuman tiap bagian. Selesaikan dulu bagian berikut:</p>
          <ul class="space-y-1.5">
            <li v-for="p in missing_parts" :key="p.id" data-test="missing-part" class="flex flex-wrap items-center gap-x-2">
              <RouterLink :to="{ name: 'summary', params: { id: p.id } }" class="font-semibold text-navy underline decoration-amber decoration-2 underline-offset-4">{{ p.title }}</RouterLink>
              <span class="text-muted">{{ p.status !== 'done' ? 'belum selesai dianalisis' : 'belum punya rangkuman' }}</span>
            </li>
          </ul>
        </div>

        <p v-if="running" data-test="summary-running" class="flex items-center gap-2 rounded-xl bg-paper px-4 py-3 text-sm text-navy">
          <Icon icon="lucide:loader-circle" class="size-4 animate-spin" />
          Menyusun rangkuman gabungan… Halaman ini memperbarui diri otomatis.
        </p>

        <template v-if="summary.overall">
          <p data-test="summary-text" class="font-read text-[15px] leading-relaxed text-ink">{{ summary.overall }}</p>
          <p v-if="summary.at" class="text-xs text-muted">Dibuat {{ formatDateTime(summary.at) }}</p>
          <p v-if="summary.outdated" data-test="summary-outdated" class="rounded-lg bg-amber/25 px-3 py-2 text-sm text-navy">Seri berubah sejak rangkuman ini dibuat. Buat ulang agar sesuai.</p>
        </template>
        <p v-else-if="summary.ready && !running && summary.status !== 'failed'" class="text-sm text-muted">Belum ada rangkuman gabungan untuk seri ini.</p>

        <p v-if="summary.status === 'failed'" role="alert" data-test="summary-failed" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">
          Rangkuman gabungan gagal dibuat. Coba lagi sebentar lagi.
        </p>
        <p v-if="actionError" role="alert" data-test="summary-action-error" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ actionError }}</p>

        <button type="button" data-test="summary-create" class="btn btn-primary btn-sm" :disabled="!summary.ready || running || starting" @click="createSummary">
          <Icon :icon="starting ? 'lucide:loader-circle' : 'lucide:sparkles'" class="size-4" :class="{ 'animate-spin': starting }" />
          {{ summary.status === 'failed' ? 'Coba lagi' : summary.overall ? 'Buat ulang' : 'Buat rangkuman gabungan' }}
        </button>
      </template>
    </section>
  </div>
</template>
