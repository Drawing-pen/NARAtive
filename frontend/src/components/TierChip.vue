<script setup>
import { TIERS } from '@/lib/content'

defineProps({ tier: { type: String, required: true }, open: { type: Boolean, default: false } })
</script>

<template>
  <span class="chip" :class="TIERS[tier]?.cls">
    <Icon :icon="open && TIERS[tier]?.icon === 'lucide:lock' ? 'lucide:lock-open' : TIERS[tier]?.icon" class="size-3" :data-test="open ? 'chip-open' : 'chip-lock'" />
    {{ TIERS[tier]?.label }}
  </span>
</template>