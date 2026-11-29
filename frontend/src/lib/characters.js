import { onBeforeUnmount, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/lib/api'

export function useCharacters(getId, isSeries = () => false) {
  const doc = ref(null)
  const data = ref(null)
  const loading = ref(true)
  const missing = ref(false)
  const error = ref('')
  const locked = ref(false)
  const starting = ref(false)
  const seriesNotReady = ref('')
  const merge = ref(null)
  const mergeError = ref('')
  const mergeStarting = ref(false)
  let timer = null

  async function load(silent = false) {
    try {
      const id = getId()
      if (isSeries()) {
        const whole = await api.get(`/collections/${id}/whole/characters`).catch((e) => {
          if (e.response?.status === 409) seriesNotReady.value = e.response.data?.detail ?? ''
          throw e
        })
        seriesNotReady.value = ''
        data.value = whole.data
        doc.value = { title: (await api.get(`/collections/${id}/whole`)).data.name, status: 'done' }
        if (!silent) loadMerge()
      } else {
        const [d, c] = await Promise.all([api.get(`/documents/${id}`), api.get(`/documents/${id}/characters`)])
        doc.value = d.data
        data.value = c.data
      }
      locked.value = false
      error.value = ''
    } catch (e) {
      if (e.response?.status === 404) missing.value = true
      else if (e.response?.status === 409 && isSeries()) doc.value = { title: 'Buku Utuh', status: 'done' }
      else if (e.response?.status === 403) {
        locked.value = true
        doc.value = isSeries() ? { title: 'Buku Utuh', status: 'done' } : (await api.get(`/documents/${getId()}`).catch(() => null))?.data ?? null
      }
      else if (!silent) error.value = errorMessage(e, 'Gagal mengambil data tokoh.')
    } finally {
      loading.value = false
    }
  }

  async function loadMerge() {
    try {
      merge.value = (await api.get(`/collections/${getId()}/whole/characters/merge`)).data
    } catch {
      merge.value = null
    }
  }

  async function pollMerge() {
    await loadMerge()
    if (merge.value?.status !== 'running') load(true)
  }

  async function startMerge() {
    mergeStarting.value = true
    mergeError.value = ''
    try {
      merge.value = (await api.post(`/collections/${getId()}/whole/characters/merge`)).data
    } catch (e) {
      mergeError.value = errorMessage(e, 'Gagal memulai penyatuan tokoh dengan AI.')
    } finally {
      mergeStarting.value = false
    }
  }

  async function start() {
    if (isSeries()) return
    starting.value = true
    error.value = ''
    try {
      const { data: next } = await api.post(`/documents/${getId()}/characters`)
      data.value = next
    } catch (e) {
      error.value = errorMessage(e, 'Gagal memulai pendeteksian tokoh.')
    } finally {
      starting.value = false
    }
  }

  onMounted(() => {
    load()
    timer = setInterval(() => {
      if (data.value?.status === 'running') load(true)
      if (isSeries() && merge.value?.status === 'running') pollMerge()
    }, 3000)
  })
  onBeforeUnmount(() => clearInterval(timer))

  return { doc, data, loading, missing, error, locked, starting, start, seriesNotReady, merge, mergeError, mergeStarting, startMerge, loadMerge }
}