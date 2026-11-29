import { nextTick, reactive } from 'vue'

export function useFieldErrors(order = []) {
  const errors = reactive({})

  function clear(field) {
    if (field) delete errors[field]
    else Object.keys(errors).forEach((key) => delete errors[key])
  }

  function set(next) {
    clear()
    Object.assign(errors, next)
    const first = order.find((field) => errors[field]) ?? Object.keys(errors)[0]
    if (first) nextTick(() => document.getElementById(first)?.focus())
    return Object.keys(errors).length === 0
  }

  const any = () => Object.keys(errors).length > 0

  return { errors, set, clear, any }
}

export const describedBy = (errors, field) => (errors[field] ? `error-${field}` : undefined)
