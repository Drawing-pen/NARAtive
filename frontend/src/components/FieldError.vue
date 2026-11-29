<script setup>
defineProps({ field: { type: String, required: true }, message: { type: String, default: '' } })
</script>

<template>
  <p v-if="message" :id="`error-${field}`" :data-test="`error-${field}`" role="alert" class="flex items-start gap-1.5 text-xs font-medium text-danger">
    <Icon icon="lucide:circle-alert" class="mt-px size-3.5 shrink-0" />
    <span>{{ message }}</span>
  </p>
</template>
