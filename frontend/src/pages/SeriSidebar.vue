<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import api from '@/lib/api'
import { hasTier } from '@/lib/auth'
import Navbar from '@/components/Navbar.vue'

const props = defineProps({ id: { type: String, required: true } })

const doc = ref({ title: 'Buku Utuh', status: 'done' })
const parts = ref([])
const open = ref(false)

async function loadSeries() {
  if (!hasTier('high')) return
  try {
    const whole = (await api.get(`/collections/${props.id}/whole`)).data
    doc.value = { title: whole.name, status: 'done', rating: whole.rating, page_count: whole.page_count, part_count: whole.part_count }
    parts.value = whole.parts
  } catch {
    doc.value = { title: 'Buku Utuh', status: 'done' }
    parts.value = []
  }
}
const route = useRoute()
onMounted(loadSeries)
watch(() => route.fullPath, loadSeries)
</script>

<template>
  <div class="min-h-screen lg:grid lg:grid-cols-[19rem_1fr]">
    <aside class="sticky top-0 hidden h-screen border-r border-line bg-white lg:block">
      <Navbar :id="id" :doc="doc" series :parts="parts" />
    </aside>

    <div data-test="mobile-bar" class="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-white px-4 py-3 lg:hidden">
      <button class="btn btn-quiet btn-sm !px-2.5" aria-label="Buka menu seri" @click="open = true">
        <Icon icon="lucide:menu" class="size-5" />
      </button>
      <p class="min-w-0 flex-1 truncate font-display text-base font-semibold text-navy">{{ doc.title }}</p>
      <RouterLink :to="{ name: 'library' }" class="btn btn-outline btn-sm">
        <Icon icon="lucide:arrow-left" class="size-4" />
        Website
      </RouterLink>
    </div>
    <div v-if="open" class="fixed inset-0 z-50 lg:hidden">
      <div class="absolute inset-0 bg-navy-deep/50" @click="open = false" />
      <aside class="absolute inset-y-0 left-0 flex w-72 max-w-[85%] flex-col bg-white shadow-xl" data-test="drawer">
        <div class="flex justify-end px-3 pt-3">
          <button class="icon-btn" aria-label="Tutup menu" @click="open = false">
            <Icon icon="lucide:x" class="size-5" />
          </button>
        </div>
        <div class="min-h-0 flex-1">
          <Navbar :id="id" :doc="doc" series :parts="parts" @navigate="open = false" />
        </div>
      </aside>
    </div>

    <main class="min-w-0">
      <RouterView :key="id" />
    </main>
  </div>
</template>
