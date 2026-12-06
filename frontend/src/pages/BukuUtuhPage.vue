<script setup>
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/lib/api'
import { hasTier } from '@/lib/auth'
import { RATINGS, num, safeFileName } from '@/lib/content'
import RatingBadge from '@/components/RatingBadge.vue'
import TierLock from '@/components/TierLock.vue'

const props = defineProps({ id: { type: String, required: true } })

const data = ref(null)
const loading = ref(true)
const missing = ref(false)
const notReady = ref('')
const error = ref('')
const locked = computed(() => !hasTier('high'))
const note = computed(() => RATINGS[data.value?.rating]?.note ?? '')

async function load() {
  loading.value = true
  missing.value = false
  notReady.value = ''
  error.value = ''
  if (locked.value) {
    loading.value = false
    return
  }
  try {
    data.value = (await api.get(`/collections/${props.id}/whole`)).data
  } catch (e) {
    const status = e.response?.status
    if (status === 404) missing.value = true
    else if (status === 409) notReady.value = errorMessage(e, 'Belum semua bagian selesai dianalisis.')
    else error.value = errorMessage(e, 'Gagal menyusun Buku Utuh.')
  } finally {
    loading.value = false
  }
}

const exporting = ref(false)
const exportError = ref('')
async function downloadPdf() {
  exporting.value = true
  exportError.value = ''
  try {
    const res = await api.get(`/collections/${props.id}/whole/export`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `NARAtive - ${safeFileName(data.value.name)}.pdf`
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 10000)
  } catch (e) {
    let msg = 'Gagal menyusun PDF. Coba lagi.'
    if (!e.response) msg = errorMessage(e)
    else if (e.response.data instanceof Blob) {
      try { msg = JSON.parse(await e.response.data.text()).detail || msg } catch { /* pakai pesan bawaan */ }
    }
    exportError.value = msg
  } finally {
    exporting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="container-page space-y-8 py-10">
    <div v-if="loading" class="flex items-center justify-center gap-2 py-24 text-muted">
      <Icon icon="lucide:loader-circle" class="size-5 animate-spin" />
      Memuat…
    </div>

    <TierLock
      v-else-if="locked"
      tier="high"
      title="Buku Utuh khusus High Tier"
      text="Gabungkan hasil analisis semua bagian sebuah seri menjadi satu buku utuh: rating, konten dewasa, dan bobot cerita dihitung dari seluruh paragraf."
    />

    <div v-else-if="missing" data-test="missing" class="card grid place-items-center gap-3 px-6 py-16 text-center">
      <Icon icon="lucide:folder-x" class="size-10 text-lavender" />
      <p class="font-display text-lg text-navy">Seri tidak ditemukan</p>
      <RouterLink :to="{ name: 'library' }" class="btn btn-primary btn-sm">Ke koleksi</RouterLink>
    </div>

    <section v-else-if="notReady" data-test="not-ready" class="card grid place-items-center gap-4 px-6 py-14 text-center">
      <Icon icon="lucide:hourglass" class="size-10 text-lavender" />
      <p class="max-w-md text-sm text-muted">{{ notReady }}</p>
      <RouterLink :to="{ name: 'library' }" class="btn btn-primary btn-sm">Ke koleksi</RouterLink>
    </section>

    <div v-else-if="error" role="alert" data-test="error" class="card grid place-items-center gap-3 px-6 py-16 text-center">
      <Icon icon="lucide:circle-alert" class="size-10 text-danger" />
      <p class="max-w-sm text-sm text-muted">{{ error }}</p>
      <button type="button" class="btn btn-primary btn-sm" @click="load()">
        <Icon icon="lucide:refresh-cw" class="size-4" />
        Coba lagi
      </button>
    </div>

    <template v-else-if="data">
      <header class="space-y-3">
        <div class="space-y-2">
          <p class="eyebrow">Buku Utuh</p>
          <h1 class="text-3xl leading-tight font-semibold break-words sm:text-4xl">{{ data.name }}</h1>
          <p data-test="totals" class="text-sm text-muted">
            {{ data.part_count }} bagian · {{ data.page_count }} halaman · {{ data.chapter_count }} bab · {{ data.paragraph_count }} paragraf
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <button type="button" data-test="export" class="btn btn-outline btn-sm" :disabled="exporting" @click="downloadPdf">
            <Icon :icon="exporting ? 'lucide:loader-circle' : 'lucide:download'" class="size-4" :class="{ 'animate-spin': exporting }" />
            {{ exporting ? 'Menyusun PDF…' : 'Unduh hasil gabungan (PDF)' }}
          </button>
          <p v-if="exportError" data-test="export-error" class="text-sm text-danger">{{ exportError }}</p>
        </div>
      </header>

      <section class="card grid gap-6 p-6 sm:grid-cols-[auto_1fr] sm:p-8">
        <div class="space-y-2">
          <p class="eyebrow">Rating gabungan</p>
          <div class="flex flex-wrap items-center gap-3">
            <RatingBadge :rating="data.rating" />
            <span data-test="age" class="font-display text-3xl font-semibold text-navy">{{ data.age_range }}</span>
          </div>
        </div>
        <p class="self-center text-sm text-muted">{{ note }}</p>
      </section>

      <section class="grid gap-5 sm:grid-cols-2">
        <article class="card space-y-3 p-6">
          <p class="eyebrow">Konten dewasa</p>
          <p data-test="adult" class="font-display text-4xl font-semibold text-navy tabular-nums">{{ num(data.adult_percent) }}%</p>
          <p class="text-sm text-muted">Paragraf yang terdeteksi memuat konten seksual atau kekerasan (bahasa kasar tidak dihitung).</p>
        </article>
        <article class="card space-y-3 p-6">
          <p class="eyebrow">Bobot cerita</p>
          <p data-test="heaviness" class="font-display text-4xl font-semibold text-navy tabular-nums">{{ num(data.heaviness) }}</p>
          <p class="text-sm text-muted">Rata-rata bobot tiap bagian, dibobot menurut jumlah paragraf.</p>
        </article>
      </section>

      <section class="card space-y-4 p-6" aria-label="Rincian rating gabungan">
        <p class="eyebrow">Rincian rating</p>
        <div class="grid gap-4 sm:grid-cols-3">
          <div v-for="d in data.dimensions" :key="d.key" class="space-y-2 rounded-xl bg-paper p-4">
            <div class="flex items-center justify-between text-sm font-semibold text-navy">
              <span>{{ d.label }}</span>
              <span class="tabular-nums">{{ num(d.percent) }}%</span>
            </div>
            <div class="h-2 overflow-hidden rounded-full bg-sand" role="progressbar" :aria-label="d.label" :aria-valuenow="d.percent" aria-valuemin="0" aria-valuemax="100">
              <div data-test="dimension-bar" class="h-full rounded-full bg-navy" :style="{ width: `${Math.min(100, d.percent)}%` }" />
            </div>
            <p class="text-xs text-muted">{{ d.paragraphs }} paragraf</p>
          </div>
        </div>
        <ul class="space-y-2 rounded-xl bg-paper p-4 text-sm leading-relaxed text-navy/90">
          <li v-for="reason in data.reasons" :key="reason" data-test="reason" class="flex items-start gap-2">
            <Icon icon="lucide:info" class="mt-0.5 size-4 shrink-0 text-lavender" />
            <span>{{ reason }}</span>
          </li>
        </ul>
        <p class="text-xs text-muted">{{ data.note }}</p>
      </section>

      <section class="card space-y-4 p-6" aria-label="Hasil tiap bagian">
        <p class="eyebrow">Hasil tiap bagian</p>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[28rem] text-sm">
            <thead>
              <tr class="border-b border-line text-left text-[11px] font-semibold tracking-wider text-muted uppercase">
                <th class="py-2 pr-3">Bagian</th>
                <th class="py-2 pr-3">Judul</th>
                <th class="py-2 pr-3 text-right">Halaman</th>
                <th class="py-2 pr-3">Rating</th>
                <th class="py-2 text-right">Konten dewasa</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in data.parts" :key="p.id" data-test="part" class="border-b border-line">
                <td class="py-3 pr-3 tabular-nums">{{ p.position }}</td>
                <td class="py-3 pr-3 font-semibold text-navy">
                  <RouterLink :to="{ name: 'document', params: { id: p.id } }" class="underline decoration-amber decoration-2 underline-offset-4 hover:text-lavender">{{ p.title }}</RouterLink>
                </td>
                <td class="py-3 pr-3 text-right tabular-nums">{{ p.page_count }}</td>
                <td class="py-3 pr-3"><RatingBadge :rating="p.rating" /></td>
                <td class="py-3 text-right tabular-nums">{{ num(p.adult_percent) }}%</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="text-xs text-muted">Hasil dihitung dari seluruh paragraf semua bagian; berkas asli tidak digabung.</p>
      </section>
    </template>
  </div>
</template>
