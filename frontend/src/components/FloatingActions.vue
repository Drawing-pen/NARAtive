<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { contactName, stampPage, whatsappLink } from '@/lib/contact'

const SHOW_AFTER = 300

const showTop = ref(false)
const href = whatsappLink('')

function onScroll() {
  showTop.value = window.scrollY > SHOW_AFTER
}

function toTop() {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(() => {
  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })
})
onBeforeUnmount(() => window.removeEventListener('scroll', onScroll))
</script>

<template>
  <div class="pointer-events-none fixed right-4 bottom-20 z-40 flex flex-col items-end gap-3 sm:right-6 sm:bottom-20" data-test="floating-actions">
    <button
      v-if="showTop"
      type="button"
      data-test="scroll-top"
      class="pointer-events-auto grid size-11 cursor-pointer place-items-center rounded-full border border-line bg-white text-navy shadow-lg transition hover:text-lavender"
      aria-label="Kembali ke atas halaman"
      title="Kembali ke atas"
      @click="toTop"
    >
      <Icon icon="lucide:arrow-up" class="size-5" />
    </button>
    <a
      v-if="href"
      :href="href"
      data-test="floating-contact"
      target="_blank"
      rel="noopener noreferrer"
      class="pointer-events-auto grid size-12 cursor-pointer place-items-center rounded-full bg-navy text-white shadow-lg transition hover:bg-navy-deep"
      :aria-label="`Hubungi ${contactName()} lewat WhatsApp`"
      :title="`Ada kendala? Hubungi ${contactName()}`"
      @click="stampPage($event)"
    >
      <Icon icon="lucide:message-circle" class="size-6" />
    </a>
  </div>
</template>
