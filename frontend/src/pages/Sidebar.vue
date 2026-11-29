<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import api from '@/lib/api'
import { hasTier } from '@/lib/auth'
import Navbar from '@/components/Navbar.vue'

const props = defineProps({ id: { type: String, required: true } })

const doc = ref(null)
const parent = ref(null)
const open = ref(false)   

async function loadDoc() {
  try {
    doc.value = (await api.get(`/documents/${props.id}`)).data
  } catch {
    doc.value = null
  }
  await loadParent()
}

async function loadParent() {
  const seriesId = doc.value?.collection_id
  if (!seriesId) {
    parent.value = null
    return
  }
  let name = ''
  try {
    name = (await api.get('/collections')).data.find((c) => c.id === seriesId)?.name ?? ''
  } catch {
    name = ''
  }
  parent.value = { id: seriesId, name, whole: hasTier('high') }
}
const route = useRoute()
onMounted(loadDoc)
watch(() => route.fullPath, loadDoc)   
</script>

<template>
  <div class="min-h-screen lg:grid lg:grid-cols-[19rem_1fr]">
    <!-- Sidebar desktop -->
    <aside class="sticky top-0 hidden h-screen border-r border-line bg-white lg:block">
      <Navbar :id="id" :doc="doc" :parent="parent" />
    </aside>

    <!-- Bilah atas -->
    <div data-test="mobile-bar" class="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-white px-4 py-3 lg:hidden">
      <button class="btn btn-quiet btn-sm !px-2.5" aria-label="Buka menu buku" @click="open = true">
        <Icon icon="lucide:menu" class="size-5" />
      </button>
      <p class="min-w-0 flex-1 truncate font-display text-base font-semibold text-navy">{{ doc?.title ?? 'Buku' }}</p>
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
          <Navbar :id="id" :doc="doc" :parent="parent" @navigate="open = false" />
        </div>
      </aside>
    </div>

    <main class="min-w-0">
      <RouterView :key="id" />
    </main>
  </div>
</template>