import { reactive } from 'vue'

export const OFFLINE_MESSAGE = 'Tidak ada koneksi internet. Periksa jaringanmu lalu coba lagi.'
export const PAGE_FAILED_MESSAGE = 'Halaman ini belum bisa dibuka karena koneksi terputus. Periksa jaringanmu lalu coba lagi.'

const BACK_VISIBLE_MS = 3000

export const network = reactive({
  online: typeof navigator === 'undefined' ? true : navigator.onLine !== false,
  justBack: false,
  notice: '',
})

let timer = null

function goOnline() {
  network.online = true
  network.justBack = true
  clearTimeout(timer)
  timer = setTimeout(() => {
    network.justBack = false
  }, BACK_VISIBLE_MS)
}

function goOffline() {
  clearTimeout(timer)
  network.online = false
  network.justBack = false
}

export function watchNetwork(target = window) {
  network.online = typeof navigator === 'undefined' ? true : navigator.onLine !== false
  target.addEventListener('online', goOnline)
  target.addEventListener('offline', goOffline)
  return () => {
    target.removeEventListener('online', goOnline)
    target.removeEventListener('offline', goOffline)
    clearTimeout(timer)
  }
}

export function isChunkError(error) {
  return /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|ChunkLoadError/i.test(String(error?.message ?? error ?? ''))
}

export function dismissNotice() {
  network.notice = ''
}
