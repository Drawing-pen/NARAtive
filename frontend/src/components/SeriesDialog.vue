<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import FieldError from '@/components/FieldError.vue'
import { describedBy, useFieldErrors } from '@/lib/validation'

const props = defineProps({
  docs: { type: Array, required: true },
  collections: { type: Array, default: () => [] },
  series: { type: Object, default: null },
  preselected: { type: Array, default: () => [] },
  saving: { type: Boolean, default: false },
  error: { type: String, default: '' },
  flags: { type: Array, default: () => [] },
})
const emit = defineEmits(['save', 'dissolve', 'close', 'clear-flags'])

const MIN_BOOKS = 2
const name = ref(props.series?.name ?? '')
const ids = ref([...(props.series?.document_ids ?? props.preselected)])
const nameInput = ref(null)

const byId = computed(() => new Map(props.docs.map((d) => [d.id, d])))
const chosen = computed(() => ids.value.map((id) => byId.value.get(id)).filter(Boolean))
const available = computed(() => props.docs.filter((d) => !ids.value.includes(d.id)))
const { errors, set: setErrors, clear: clearError } = useFieldErrors(['nama-seri', 'urutan-baca'])
const pendingMoves = ref([])
const movesConfirmed = ref(false)
const moves = computed(() => chosen.value.map((d) => ({ id: d.id, title: d.title, from: seriesOf(d) })).filter((m) => m.from))

const seriesOf = (doc) => props.collections.find((c) => c.id !== props.series?.id && c.document_ids.includes(doc.id))?.name

function move(i, delta) {
  const j = i + delta
  if (j < 0 || j >= ids.value.length) return
  const next = [...ids.value]
  ;[next[i], next[j]] = [next[j], next[i]]
  ids.value = next
}
const remove = (id) => (ids.value = ids.value.filter((i) => i !== id))
const add = (id) => {
  ids.value.push(id)
  clearError('urutan-baca')
}
function makeAnchor(i) {
  if (i <= 0) return
  const next = [...ids.value]
  const [picked] = next.splice(i, 1)
  next.unshift(picked)
  ids.value = next
}
function validate() {
  const found = {}
  if (!name.value.trim()) found['nama-seri'] = 'Nama seri wajib diisi.'
  if (chosen.value.length < MIN_BOOKS) found['urutan-baca'] = `Pilih minimal ${MIN_BOOKS} buku untuk dijadikan seri.`
  return setErrors(found)
}
const payload = () => ({ name: name.value.trim(), ids: chosen.value.map((d) => d.id) })
const submit = () => {
  if (props.saving) return
  if (!validate()) return
  if (moves.value.length && !movesConfirmed.value) {
    pendingMoves.value = moves.value
    return
  }
  emit('save', payload())
}
const confirmMoves = () => {
  movesConfirmed.value = true
  pendingMoves.value = []
  submit()
}
const cancelMoves = () => {
  pendingMoves.value = []
}
const forceSave = () => emit('save', { ...payload(), force: true })
const dropFlagged = () => {
  const flagged = new Set(props.flags.map((f) => f.id))
  ids.value = ids.value.filter((id) => !flagged.has(id))
  emit('clear-flags')
}
watch(
  ids,
  () => {
    movesConfirmed.value = false
    pendingMoves.value = []
    if (props.flags.length) emit('clear-flags')
  },
  { deep: true },
)

onMounted(() => nameInput.value?.focus())
</script>

<template>
  <div class="fixed inset-0 z-50 grid place-items-center bg-navy-deep/50 px-4 py-6" @click.self="!saving && emit('close')" @keydown.esc="!saving && emit('close')">
    <div role="dialog" aria-modal="true" aria-labelledby="seri-judul" class="card flex max-h-full w-full max-w-xl flex-col gap-4 overflow-y-auto p-6 shadow-xl">
      <div class="flex items-start gap-3">
        <span class="grid size-10 shrink-0 place-items-center text-navy"><Icon icon="lucide:layers" class="size-5" /></span>
        <div class="space-y-1">
          <h2 id="seri-judul" class="text-xl font-semibold">{{ series ? 'Ubah seri' : 'Buat seri buku' }}</h2>
          <p class="text-sm text-muted">Kelompokkan buku yang saling bersambung agar koleksimu lebih rapi. Tiap buku tetap dianalisis sendiri.</p>
        </div>
      </div>

      <label class="block space-y-1.5">
        <span class="eyebrow">Nama seri</span>
        <input
          id="nama-seri"
          ref="nameInput"
          v-model="name"
          type="text"
          maxlength="150"
          placeholder="mis. Trilogi Bumi"
          :aria-invalid="Boolean(errors['nama-seri'])"
          :aria-describedby="describedBy(errors, 'nama-seri')"
          @input="clearError('nama-seri')"
          class="w-full rounded-lg border border-line bg-paper px-3 py-2 text-sm text-navy focus:border-lavender focus:outline-none"
          @keydown.enter.prevent="submit"
        />
        <FieldError field="nama-seri" :message="errors['nama-seri']" />
      </label>

      <div id="urutan-baca" tabindex="-1" class="space-y-2 outline-none">
        <p class="eyebrow">Urutan baca ({{ chosen.length }} buku, minimal {{ MIN_BOOKS }})</p>
        <p v-if="chosen.length" data-test="anchor-hint" class="text-xs text-muted">Buku pertama menjadi buku acuan: buku-buku lain harus nyambung dengan buku ini.</p>
        <ol v-if="chosen.length" class="space-y-1.5">
          <li v-for="(d, i) in chosen" :key="d.id" class="flex items-center gap-2 rounded-lg bg-paper px-3 py-2">
            <span class="grid size-6 shrink-0 place-items-center rounded-full bg-navy text-xs font-semibold text-white">{{ i + 1 }}</span>
            <span class="min-w-0 flex-1 truncate text-sm font-semibold text-navy" :title="d.title">{{ d.title }}</span>
            <span v-if="i === 0" data-test="anchor-badge" class="shrink-0 rounded-md bg-amber/30 px-2 py-0.5 text-[11px] font-semibold text-navy">Buku acuan</span>
            <button v-else type="button" data-test="make-anchor" class="btn btn-quiet btn-sm !px-2 text-xs" :aria-label="`Jadikan ${d.title} buku acuan`" @click="makeAnchor(i)">Jadikan acuan</button>
            <button type="button" class="icon-btn" :disabled="i === 0" :aria-label="`Naikkan ${d.title}`" @click="move(i, -1)">
              <Icon icon="lucide:chevron-up" class="size-4" />
            </button>
            <button type="button" class="icon-btn" :disabled="i === chosen.length - 1" :aria-label="`Turunkan ${d.title}`" @click="move(i, 1)">
              <Icon icon="lucide:chevron-down" class="size-4" />
            </button>
            <button type="button" class="icon-btn icon-btn-danger" :aria-label="`Keluarkan ${d.title} dari seri`" @click="remove(d.id)">
              <Icon icon="lucide:x" class="size-4" />
            </button>
          </li>
        </ol>
        <p v-else class="rounded-lg border border-dashed border-line px-3 py-4 text-center text-sm text-muted">Belum ada buku dipilih. Tambahkan dari daftar di bawah.</p>
        <FieldError field="urutan-baca" :message="errors['urutan-baca']" />
      </div>

      <div v-if="available.length" class="space-y-2">
        <p class="eyebrow">Tambahkan buku</p>
        <ul class="max-h-48 space-y-1.5 overflow-y-auto">
          <li v-for="d in available" :key="d.id" class="flex items-center gap-2 rounded-lg border border-line px-3 py-2">
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm text-navy" :title="d.title">{{ d.title }}</span>
              <span v-if="seriesOf(d)" class="block truncate text-xs text-muted">Akan dipindah dari seri "{{ seriesOf(d) }}"</span>
            </span>
            <button type="button" class="btn btn-quiet btn-sm" :aria-label="`Tambahkan ${d.title}`" @click="add(d.id)">
              <Icon icon="lucide:plus" class="size-4" />
              Tambah
            </button>
          </li>
        </ul>
      </div>

      <section v-if="pendingMoves.length" data-test="moves" class="space-y-3 rounded-xl border border-amber/60 bg-amber/15 p-4" role="alert">
        <p class="flex items-start gap-2 text-sm font-semibold text-navy">
          <Icon icon="lucide:triangle-alert" class="mt-0.5 size-4 shrink-0" />
          Buku berikut akan dipindah dari seri lain
        </p>
        <ul class="space-y-1.5 text-sm text-navy">
          <li v-for="m in pendingMoves" :key="m.id" data-test="move-item"><strong>{{ m.title }}</strong> dari seri "{{ m.from }}"</li>
        </ul>
        <p class="text-xs text-muted">Buku itu tidak lagi menjadi anggota seri asalnya. Seri asal yang tinggal satu buku atau kosong ikut dibubarkan.</p>
        <div class="flex flex-wrap gap-2">
          <button type="button" data-test="confirm-move" class="btn btn-primary btn-sm" :disabled="saving" @click="confirmMoves">Ya, pindahkan</button>
          <button type="button" data-test="cancel-move" class="btn btn-quiet btn-sm" :disabled="saving" @click="cancelMoves">Kembali</button>
        </div>
      </section>

      <section v-if="flags.length" data-test="flags" class="space-y-3 rounded-xl border border-amber/60 bg-amber/15 p-4" role="alert">
        <p class="flex items-start gap-2 text-sm font-semibold text-navy">
          <Icon icon="lucide:triangle-alert" class="mt-0.5 size-4 shrink-0" />
          Buku ini tampak tidak nyambung dengan buku acuan
        </p>
        <ul class="space-y-1.5 text-sm text-navy">
          <li v-for="f in flags" :key="f.id" data-test="flag"><strong>{{ f.title }}</strong>: {{ f.reason }}</li>
        </ul>
        <div class="flex flex-wrap gap-2">
          <button type="button" data-test="drop-flagged" class="btn btn-outline btn-sm" :disabled="saving" @click="dropFlagged">Keluarkan buku itu</button>
          <button type="button" data-test="force-save" class="btn btn-quiet btn-sm" :disabled="saving" @click="forceSave">Tetap simpan</button>
        </div>
      </section>

      <p v-if="error" role="alert" class="rounded-lg bg-danger/10 px-3 py-2.5 text-sm text-danger">{{ error }}</p>

      <div class="flex flex-wrap items-center justify-between gap-2">
        <button v-if="series" type="button" class="btn btn-quiet btn-sm hover:!bg-danger/10 hover:!text-danger" :disabled="saving" title="E-book di dalamnya tidak ikut terhapus" @click="emit('dissolve')">
          <Icon icon="lucide:ungroup" class="size-4" />
          Bubarkan seri
        </button>
        <span v-else />
        <div class="flex gap-2">
          <button type="button" class="btn btn-quiet btn-sm" :disabled="saving" @click="emit('close')">Batal</button>
          <button type="button" class="btn btn-primary btn-sm" :disabled="saving" @click="submit">
            <Icon :icon="saving ? 'lucide:loader-circle' : 'lucide:save'" class="size-4" :class="{ 'animate-spin': saving }" />
            {{ saving ? 'Menyimpan…' : 'Simpan seri' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
