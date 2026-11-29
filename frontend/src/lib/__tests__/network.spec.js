import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { OFFLINE_MESSAGE, PAGE_FAILED_MESSAGE, dismissNotice, isChunkError, network, watchNetwork } from '@/lib/network'

let stop = () => {}

beforeEach(() => {
  vi.useFakeTimers()
  network.online = true
  network.justBack = false
  network.notice = ''
})
afterEach(() => {
  stop()
  stop = () => {}
  Object.defineProperty(navigator, 'onLine', { value: true, configurable: true })
  vi.useRealTimers()
})

describe('status koneksi', () => {
  it('membaca keadaan awal dari peramban', () => {
    Object.defineProperty(navigator, 'onLine', { value: false, configurable: true })
    stop = watchNetwork()
    expect(network.online).toBe(false)
  })

  it('kejadian offline menandai tidak ada koneksi', () => {
    stop = watchNetwork()
    window.dispatchEvent(new Event('offline'))
    expect(network.online).toBe(false)
    expect(network.justBack).toBe(false)
  })

  it('kejadian online menandai koneksi kembali selama tiga detik', () => {
    stop = watchNetwork()
    window.dispatchEvent(new Event('offline'))
    window.dispatchEvent(new Event('online'))
    expect(network.online).toBe(true)
    expect(network.justBack).toBe(true)
    vi.advanceTimersByTime(2999)
    expect(network.justBack).toBe(true)
    vi.advanceTimersByTime(1)
    expect(network.justBack).toBe(false)
  })

  it('offline lagi sebelum tiga detik membatalkan tanda koneksi kembali', () => {
    stop = watchNetwork()
    window.dispatchEvent(new Event('online'))
    window.dispatchEvent(new Event('offline'))
    expect(network.justBack).toBe(false)
    vi.advanceTimersByTime(5000)
    expect(network.online).toBe(false)
  })

  it('setelah dihentikan, kejadian jaringan tidak lagi memengaruhi keadaan', () => {
    const unwatch = watchNetwork()
    unwatch()
    window.dispatchEvent(new Event('offline'))
    expect(network.online).toBe(true)
  })
})

describe('galat memuat halaman', () => {
  it.each([
    'Failed to fetch dynamically imported module: https://x/assets/KoleksiPage-abc.js',
    'Importing a module script failed.',
    'error loading dynamically imported module',
    'ChunkLoadError: Loading chunk 5 failed',
  ])('%s dikenali sebagai galat potongan halaman', (message) => {
    expect(isChunkError(new Error(message))).toBe(true)
  })

  it('galat lain tidak dikenali', () => {
    expect(isChunkError(new Error('Cannot read properties of undefined'))).toBe(false)
    expect(isChunkError(null)).toBe(false)
    expect(isChunkError(undefined)).toBe(false)
  })

  it('menerima teks biasa juga', () => {
    expect(isChunkError('Failed to fetch dynamically imported module')).toBe(true)
  })

  it('dismissNotice mengosongkan pemberitahuan', () => {
    network.notice = PAGE_FAILED_MESSAGE
    dismissNotice()
    expect(network.notice).toBe('')
  })

  it('pesan-pesan ramah dan tidak teknis', () => {
    for (const text of [OFFLINE_MESSAGE, PAGE_FAILED_MESSAGE]) {
      expect(text.toLowerCase()).not.toMatch(/backend|chunk|module/)
    }
  })
})
