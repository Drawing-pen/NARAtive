<script setup>
import { computed, ref } from 'vue'
import FieldError from '@/components/FieldError.vue'

const props = defineProps({
  id: { type: String, required: true },
  label: { type: String, required: true },
  modelValue: { type: String, default: '' },
  error: { type: String, default: '' },
  autocomplete: { type: String, default: 'current-password' },
  placeholder: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'edit'])

const visible = ref(false)
const describedBy = computed(() => (props.error ? `error-${props.id}` : undefined))

function onInput(event) {
  emit('update:modelValue', event.target.value)
  emit('edit')
}
</script>

<template>
  <div class="space-y-1.5">
    <label :for="id" class="text-sm font-semibold text-navy">{{ label }}</label>
    <div class="relative">
      <input
        :id="id"
        :value="modelValue"
        class="input !pr-11"
        :type="visible ? 'text' : 'password'"
        :autocomplete="autocomplete"
        :placeholder="placeholder"
        maxlength="72"
        :aria-invalid="Boolean(error)"
        :aria-describedby="describedBy"
        @input="onInput"
      />
      <button
        type="button"
        data-test="toggle-visibility"
        class="icon-btn absolute top-1/2 right-1 -translate-y-1/2"
        :aria-label="visible ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'"
        :aria-pressed="visible"
        @click="visible = !visible"
      >
        <Icon :icon="visible ? 'lucide:eye-off' : 'lucide:eye'" class="size-4" />
      </button>
    </div>
    <FieldError :field="id" :message="error" />
  </div>
</template>
