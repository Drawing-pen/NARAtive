<script setup>
import { computed } from 'vue'
import { hasTier } from '@/lib/auth'
import AuthImage from '@/components/AuthImage.vue'
import PictureControls from '@/components/PictureControls.vue'
import TierLock from '@/components/TierLock.vue'
import { useCharacters } from '@/lib/characters'
import NotNovelNotice from '@/components/NotNovelNotice.vue'
import ProgressLoader from '@/components/ProgressLoader.vue'
import { LOADING_TIPS, formatDateTime, initials } from '@/lib/content'

const props = defineProps({ id: { type: String, required: true }, series: { type: Boolean, default: false } })

const { doc, data, loading, missing, error, locked, starting, start, seriesNotReady, merge, mergeError, mergeStarting, startMerge } = useCharacters(() => props.id, () => props.series)
const canCreate = computed(() => !props.series && hasTier('middle'))
const photoPath = (c) => (props.series ? `/collections/${props.id}/whole/characters/${c.id}/photo` : `/documents/${props.id}/characters/${c.id}/photo`)
const relationsRoute = computed(() => ({ name: props.series ? 'whole-relations' : 'relations', params: { id: props.id } }))

function photoChanged(c, has) {
  c.has_photo = has
  c.photoVersion = (c.photoVersion ?? 0) + 1
}

</script>

<template>
  <div class="container-page space-y-8 py-10">
    <div v-if="loading" class="flex items-center justify-center gap-2 py-24 text-muted">
      <Icon icon="lucide:loader-circle" class="size-5 animate-spin" />
      Memuat…
    </div>

    <div v-else-if="missing" class="card grid place-items-center gap-3 px-6 py-16 text-center">
      <Icon icon="lucide:file-x" class="size-10 text-lavender" />
      <p class="font-display text-lg text-navy">Dokumen tidak ditemukan</p>
      <RouterLink :to="{ name: 'library' }" class="btn btn-primary btn-sm">Ke koleksi</RouterLink>
    </div>

    <template v-else-if="doc">
      <section class="space-y-2">
        <p class="eyebrow">{{ series ? 'Tokoh gabungan' : 'Deskripsi tokoh' }}</p>
        <h1 class="text-3xl leading-tight font-semibold break-words sm:text-4xl">{{ doc.title }}</h1>
      </section>

      <p v-if="error" role="alert" class="flex items-start gap-2 rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">
        <Icon icon="lucide:circle-alert" class="mt-0.5 size-4 shrink-0" />
        {{ error }}
      </p>

      <NotNovelNotice v-if="doc.status === 'not_novel'" :id="id" />

      <TierLock
        v-else-if="locked"
        tier="middle"
        title="Fitur khusus Middle Tier"
        text="Deteksi tokoh dan relasi tersedia untuk pengguna Middle Tier ke atas. Hasil yang sudah pernah dibuat tetap bisa dilihat."
      />

      <section v-else-if="doc.status !== 'done'" class="card grid place-items-center gap-3 px-6 py-14 text-center">
        <Icon icon="lucide:hourglass" class="size-10 text-lavender" />
        <p class="max-w-md text-sm text-muted">Tokoh bisa dideteksi setelah analisis buku ini selesai.</p>
        <RouterLink :to="{ name: 'document', params: { id } }" class="btn btn-primary btn-sm">Lihat status analisis</RouterLink>
      </section>

      <section v-else-if="series && seriesNotReady" class="card grid place-items-center gap-3 px-6 py-14 text-center" data-test="series-not-ready">
        <Icon icon="lucide:hourglass" class="size-10 text-lavender" />
        <p class="max-w-md text-sm text-muted">{{ seriesNotReady }}</p>
        <RouterLink :to="{ name: 'whole', params: { id } }" class="btn btn-primary btn-sm">Kembali ke Buku Utuh</RouterLink>
      </section>

      <section v-else-if="!data?.status" class="card grid place-items-center gap-4 px-6 py-14 text-center">
        <Icon icon="lucide:contact-round" class="size-12 text-navy" />
        <div class="space-y-1">
          <h2 class="text-2xl font-semibold">Deteksi tokoh cerita</h2>
          <p class="max-w-md text-sm text-muted">
            Sistem mengenali nama tokoh dari teks buku, menggabungkan nama panggilan yang merujuk ke orang yang sama, lalu menyusun deskripsi dan relasinya.
            Prosesnya berjalan di server dan bisa memakan waktu beberapa menit.
          </p>
        </div>
        <button v-if="canCreate" class="btn btn-primary" :disabled="starting" @click="start()">
          <Icon :icon="starting ? 'lucide:loader-circle' : 'lucide:scan-search'" class="size-4.5" :class="{ 'animate-spin': starting }" />
          Deteksi tokoh
        </button>
      </section>

      <section v-else-if="data.status === 'running'" class="card grid place-items-center px-6 py-14">
        <ProgressLoader
          :percent="data.progress"
          title="Sedang mendeteksi tokoh"
          detail="Halaman ini memperbarui diri otomatis saat hasilnya siap."
          :tips="LOADING_TIPS.characters"
          icon="lucide:users"
        />
      </section>

      <section v-else-if="data.status === 'failed'" class="card grid place-items-center gap-4 px-6 py-14 text-center">
        <Icon icon="lucide:circle-x" class="size-12 text-danger" />
        <div class="space-y-1">
          <h2 class="text-2xl font-semibold">Tokoh gagal dideteksi</h2>
          <p class="max-w-md text-sm text-muted">Layanan AI belum bisa dihubungi atau gagal membaca buku ini. Coba lagi sebentar lagi.</p>
        </div>
        <button v-if="canCreate" class="btn btn-primary btn-sm" :disabled="starting" @click="start()">
          <Icon icon="lucide:refresh-cw" class="size-4" />
          Coba lagi
        </button>
      </section>

      <section v-else-if="!data.characters.length" class="card grid place-items-center gap-4 px-6 py-14 text-center">
        <Icon icon="lucide:user-x" class="size-12 text-lavender" />
        <div class="space-y-1">
          <h2 class="text-2xl font-semibold">Tokoh tidak terdeteksi</h2>
          <p class="max-w-md text-sm text-muted">Sistem tidak menemukan nama tokoh yang cukup sering disebut di buku ini.</p>
        </div>
        <button v-if="canCreate" class="btn btn-quiet btn-sm" :disabled="starting" @click="start()">
          <Icon icon="lucide:refresh-cw" class="size-4" />
          Deteksi ulang
        </button>
      </section>

      <template v-else>
        <div class="flex flex-wrap items-center justify-between gap-3">
          <p class="text-sm text-muted">{{ data.characters.length }} tokoh terdeteksi, diurutkan dari yang paling sering disebut.</p>
          <div class="flex flex-wrap gap-2">
            <RouterLink :to="relationsRoute" class="btn btn-primary btn-sm">
              <Icon icon="lucide:git-fork" class="size-4" />
              Lihat relasi tokoh
            </RouterLink>
            <button v-if="canCreate" class="btn btn-quiet btn-sm" :disabled="starting" @click="start()">
              <Icon icon="lucide:refresh-cw" class="size-4" />
              Deteksi ulang
            </button>
          </div>
        </div>

        <section v-if="series && merge" class="card space-y-3 p-5" aria-label="Satukan nama berbeda dengan AI" data-test="merge-card">
          <p class="eyebrow">Satukan nama berbeda dengan AI</p>
          <p class="text-sm text-muted">Tokoh disatukan lewat nama yang sama. Untuk tokoh yang disebut dengan nama berbeda di tiap bagian, AI bisa memeriksa kemungkinan mereka orang yang sama.</p>
          <p v-if="!merge.ready" data-test="merge-unready" class="rounded-lg bg-paper px-3 py-2 text-sm text-navy">Deteksi tokoh di semua bagian dulu sebelum menyatukan dengan AI.</p>
          <p v-else-if="!merge.available" data-test="merge-unavailable" class="rounded-lg bg-paper px-3 py-2 text-sm text-navy">Layanan AI belum tersedia di server.</p>
          <p v-if="merge.status === 'running'" data-test="merge-running" class="flex items-center gap-2 rounded-lg bg-paper px-3 py-2 text-sm text-navy">
            <Icon icon="lucide:loader-circle" class="size-4 animate-spin" />
            AI sedang memeriksa tokoh… Halaman ini memperbarui diri otomatis.
          </p>
          <p v-if="merge.applied" data-test="merge-done" class="text-sm text-navy">
            {{ merge.merged }} kelompok tokoh disatukan oleh AI<template v-if="merge.at"> · {{ formatDateTime(merge.at) }}</template>.
          </p>
          <p v-if="merge.outdated" data-test="merge-outdated" class="rounded-lg bg-amber/25 px-3 py-2 text-sm text-navy">Tokoh seri berubah sejak hasil ini dibuat. Jalankan ulang agar sesuai.</p>
          <p v-if="merge.status === 'failed'" role="alert" data-test="merge-failed" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">Penyatuan dengan AI gagal. Coba lagi sebentar lagi.</p>
          <p v-if="mergeError" role="alert" data-test="merge-error" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ mergeError }}</p>
          <button type="button" data-test="merge-create" class="btn btn-primary btn-sm" :disabled="!merge.ready || !merge.available || merge.status === 'running' || mergeStarting" @click="startMerge">
            <Icon :icon="mergeStarting ? 'lucide:loader-circle' : 'lucide:sparkles'" class="size-4" :class="{ 'animate-spin': mergeStarting }" />
            {{ merge.status === 'failed' ? 'Coba lagi' : merge.applied || merge.outdated ? 'Jalankan ulang' : 'Satukan dengan AI' }}
          </button>
        </section>

        <section class="grid gap-5 sm:grid-cols-2 lg:grid-cols-3" aria-label="Daftar tokoh">
          <article v-for="c in data.characters" :key="c.id" class="card flex flex-col gap-4 p-5">
            <div class="flex items-center gap-3">
              <span
                class="grid size-12 shrink-0 place-items-center overflow-hidden rounded-full bg-navy font-display text-lg font-semibold text-white"
                :aria-hidden="!c.has_photo"
              >
                <AuthImage :path="photoPath(c)" :active="c.has_photo" :version="c.photoVersion ?? 0" :alt="`Foto ${c.name}`">{{ initials(c.name) }}</AuthImage>
              </span>
              <div class="min-w-0 flex-1 space-y-1">
                <h2 class="truncate text-lg leading-snug font-semibold" :title="c.name">{{ c.name }}</h2>
              </div>
            </div>
            <p v-if="c.aliases" class="text-xs text-muted">Juga disebut: {{ c.aliases }}</p>
            <p class="text-sm leading-relaxed text-navy/90">{{ c.biodata }}</p>
            <PictureControls
              v-if="!series"
              class="mt-auto"
              :path="photoPath(c)"
              :has-picture="c.has_photo"
              label="Ganti foto"
              @changed="photoChanged(c, $event)"
            />
          </article>
        </section>

        <p class="flex items-start gap-2 text-xs text-muted">
          <Icon icon="lucide:info" class="mt-0.5 size-3.5 shrink-0" />
          Tokoh dikenali otomatis dari nama di teks dan deskripsinya disusun AI dari kutipan cerita, jadi bisa keliru: misalnya dua tokoh yang tergabung atau terpisah, atau nama tempat yang terbaca sebagai tokoh. Urutan tokoh mengikuti jumlah sebutan nama, jadi pada cerita berkata ganti orang pertama (“aku”) tokoh utama bisa tampak di urutan bawah.
        </p>
      </template>
    </template>
  </div>
</template>