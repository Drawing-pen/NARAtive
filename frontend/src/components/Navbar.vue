<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { auth, hasTier, logout } from '@/lib/auth'
import ContactButton from '@/components/ContactButton.vue'
import Logo from '@/components/Logo.vue'
import RatingBadge from '@/components/RatingBadge.vue'
import TierChip from '@/components/TierChip.vue'
import UserAvatar from '@/components/UserAvatar.vue'

const props = defineProps({ id: { type: String, required: true }, doc: { type: Object, default: null }, series: { type: Boolean, default: false }, parent: { type: Object, default: null }, parts: { type: Array, default: () => [] } })
defineEmits(['navigate'])

const router = useRouter()

const LOCK_TITLE = 'Terkunci: dokumen ini bukan novel'
const novelOnly = [
  { name: 'reader', icon: 'lucide:book-open', label: 'Mode baca' },
  { name: 'summary', icon: 'lucide:scroll-text', label: 'Rangkuman', min: 'middle' },
  { name: 'characters', icon: 'lucide:contact-round', label: 'Deskripsi tokoh', min: 'middle' },
  { name: 'relations', icon: 'lucide:git-fork', label: 'Relasi tokoh', min: 'middle' },
]
const TIER_NAME = { middle: 'Middle', high: 'High' }
const needs = (item) => (item.min && !hasTier(item.min) ? `Butuh paket ${TIER_NAME[item.min]}` : undefined)
const seriesItems = [
  { name: 'whole-reader', icon: 'lucide:book-open', label: 'Mode baca', min: 'high' },
  { name: 'whole-summary', icon: 'lucide:scroll-text', label: 'Rangkuman', min: 'high' },
  { name: 'whole-characters', icon: 'lucide:contact-round', label: 'Deskripsi tokoh', min: 'high' },
  { name: 'whole-relations', icon: 'lucide:git-fork', label: 'Relasi tokoh', min: 'high' },
]
const items = computed(() => (props.series ? seriesItems : novelOnly))
const resultRoute = computed(() => (props.series ? 'whole' : 'document'))
const locked = computed(() => !props.series && props.doc?.status === 'not_novel')

function keluar() {
  logout()
  router.push({ name: 'home' })
}

const itemCls =
  'flex items-center gap-3 rounded-lg px-3 py-2.5 text-[15px] font-semibold text-navy transition hover:bg-sand aria-[current=page]:bg-navy aria-[current=page]:text-white aria-[current=page]:hover:bg-navy'
</script>

<template>
  <div class="flex h-full flex-col gap-6 overflow-y-auto p-4">
    <RouterLink :to="{ name: 'library' }" class="btn btn-outline btn-sm w-full justify-start" @click="$emit('navigate')">
      <Icon icon="lucide:arrow-left" class="size-4" />
      Kembali ke website
    </RouterLink>

    <RouterLink
      v-if="parent"
      data-test="parent-link"
      :to="parent.whole ? { name: 'whole', params: { id: parent.id } } : { name: 'library' }"
      class="btn btn-accent btn-sm w-full justify-start"
      @click="$emit('navigate')"
    >
      <Icon :icon="parent.whole ? 'lucide:book-copy' : 'lucide:library'" class="size-4" />
      <span class="min-w-0 flex-1 truncate text-left">{{ parent.whole ? 'Kembali ke Buku Utuh' : 'Lihat seri di Koleksi' }}<template v-if="parent.name">: {{ parent.name }}</template></span>
    </RouterLink>

    <div class="space-y-3 rounded-xl bg-paper p-4">
      <p class="eyebrow">{{ series ? 'Buku Utuh' : 'Sedang dibuka' }}</p>
      <template v-if="doc">
        <p class="line-clamp-3 font-display text-lg leading-snug font-semibold text-navy" :title="doc.title">{{ doc.title }}</p>
        <div class="flex flex-wrap items-center gap-2 text-xs text-muted">
          <RatingBadge v-if="doc.rating" :rating="doc.rating" />
          <span v-if="series && doc.part_count" data-test="part-count">{{ doc.part_count }} bagian ·</span>
          <span v-if="doc.page_count != null">{{ doc.page_count }} halaman</span>
        </div>
      </template>
      <div v-else class="space-y-2" aria-hidden="true">
        <div class="h-4 w-4/5 rounded bg-sand" />
        <div class="h-3 w-2/5 rounded bg-sand" />
      </div>
    </div>

    <nav class="space-y-1" aria-label="Menu buku">
      <p class="eyebrow px-3 pb-1">Utama</p>
      <RouterLink :to="{ name: resultRoute, params: { id } }" :class="itemCls" @click="$emit('navigate')">
        <Icon icon="lucide:chart-no-axes-column" class="size-5" />
        Hasil analisis
      </RouterLink>
      <RouterLink v-for="item in items" :key="item.name" :to="{ name: item.name, params: { id } }" :class="itemCls" :title="locked ? LOCK_TITLE : needs(item)" @click="$emit('navigate')">
        <Icon :icon="item.icon" class="size-5" />
        <span class="min-w-0 flex-1 truncate">{{ item.label }}</span>
        <Icon v-if="locked" data-test="lock" icon="lucide:lock" class="size-4 shrink-0 text-muted" />
        <template v-else-if="item.min">
          <Icon v-if="needs(item)" data-test="tier-lock" icon="lucide:lock" class="size-4 shrink-0 text-muted" />
          <TierChip data-test="tier-chip" :tier="item.min" :open="!needs(item)" />
        </template>
      </RouterLink>
      <RouterLink v-if="!series" :to="{ name: 'sensitivity', params: { id } }" :class="itemCls" :title="hasTier('high') ? undefined : 'Butuh paket High'" @click="$emit('navigate')">
        <Icon icon="lucide:sliders-horizontal" class="size-5" />
        <span class="min-w-0 flex-1 truncate">Profil sensitivitas</span>
        <Icon v-if="!hasTier('high')" data-test="tier-lock" icon="lucide:lock" class="size-4 shrink-0 text-muted" />
        <TierChip data-test="tier-chip" tier="high" :open="hasTier('high')" />
      </RouterLink>
    </nav>

    <nav v-if="series && parts.length" class="space-y-1" aria-label="Bagian seri" data-test="parts-nav">
      <p class="eyebrow px-3 pb-1">Bagian seri</p>
      <RouterLink v-for="p in parts" :key="p.id" :to="{ name: 'document', params: { id: p.id } }" :class="itemCls" @click="$emit('navigate')">
        <span class="grid size-5 shrink-0 place-items-center text-xs tabular-nums">{{ p.position }}</span>
        <span class="min-w-0 flex-1 truncate">{{ p.title }}</span>
      </RouterLink>
    </nav>

    <div class="mt-auto space-y-4">
      <ContactButton label="Ada kendala? Hubungi via WhatsApp" class="w-full justify-start" />
      <div class="flex items-center gap-3 rounded-xl bg-paper p-3">
        <RouterLink :to="{ name: 'profile' }" class="flex min-w-0 flex-1 items-center gap-3 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-lavender" title="Buka profil" @click="$emit('navigate')">
          <UserAvatar :name="auth.user?.name" />
          <span class="min-w-0 flex-1">
            <span class="block truncate text-sm font-semibold text-navy" :title="auth.user?.name">{{ auth.user?.name }}</span>
            <span class="block truncate text-xs text-muted" :title="auth.user?.email">{{ auth.user?.email }}</span>
          </span>
        </RouterLink>
        <button type="button" class="btn btn-outline btn-sm shrink-0" @click="keluar">
          <Icon icon="lucide:log-out" class="size-4" />
          Keluar
        </button>
      </div>
      <Logo class="scale-90 origin-left" />
    </div>
  </div>
</template>