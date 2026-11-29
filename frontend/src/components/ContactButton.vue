<script setup>
import { computed } from 'vue'
import { contactName, stampPage, whatsappLink } from '@/lib/contact'

const props = defineProps({
  topic: { type: String, default: '' },
  label: { type: String, default: 'Hubungi via WhatsApp' },
  tone: { type: String, default: 'outline' },
})

const href = computed(() => whatsappLink(props.topic))
const toneClass = computed(() => (props.tone === 'light' ? 'text-white/80 hover:text-amber' : 'btn btn-outline btn-sm'))
</script>

<template>
  <a
    v-if="href"
    data-test="contact"
    :href="href"
    target="_blank"
    rel="noopener noreferrer"
    :title="`Ada kendala? Hubungi ${contactName()}`"
    class="inline-flex items-center gap-2 text-sm font-semibold transition"
    :class="toneClass"
    @click="stampPage($event, topic)"
  >
    <Icon icon="lucide:message-circle" class="size-4 shrink-0" />
    {{ label }}
  </a>
</template>
