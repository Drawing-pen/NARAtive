import { afterEach, describe, expect, it } from 'vitest'
import { errorMessage } from '@/lib/api'

const setOnline = (value) => Object.defineProperty(navigator, 'onLine', { value, configurable: true })
afterEach(() => setOnline(true))

const http = (status, data) => Object.assign(new Error('x'), { response: { status, data } })

describe('errorMessage', () => {
  it('tanpa internet memberi pesan koneksi yang ramah', () => {
    setOnline(false)
    expect(errorMessage(new Error('Network Error'))).toBe('Tidak ada koneksi internet. Periksa jaringanmu lalu coba lagi.')
  })

  it('internet ada tetapi server tidak menjawab memberi pesan server', () => {
    setOnline(true)
    expect(errorMessage(new Error('Network Error'))).toBe('Server belum bisa dihubungi. Coba lagi sebentar lagi.')
  })

  it('tidak menyebut backend atau istilah teknis', () => {
    for (const online of [true, false]) {
      setOnline(online)
      expect(errorMessage(new Error('x')).toLowerCase()).not.toMatch(/backend|berjalan/)
    }
  })

  it('pesan dari server dipakai apa adanya', () => {
    expect(errorMessage(http(400, { detail: 'Kata sandi lama salah.' }))).toBe('Kata sandi lama salah.')
  })

  it('penolakan karena paket tidak menghasilkan pesan karena dialognya sudah muncul', () => {
    expect(errorMessage(Object.assign(new Error('x'), { tierDenied: true }))).toBe('')
  })

  it('username terlalu panjang disebut sebagai username', () => {
    const error = http(422, { detail: [{ loc: ['body', 'name'], type: 'string_too_long' }] })
    expect(errorMessage(error)).toBe('Username terlalu panjang.')
  })

  it('terlalu pendek menyebut batas minimal', () => {
    const error = http(422, { detail: [{ loc: ['body', 'password'], type: 'string_too_short', ctx: { min_length: 8 } }] })
    expect(errorMessage(error)).toBe('Kata sandi terlalu pendek (min. 8 karakter).')
  })

  it('tanpa detail memakai pesan cadangan', () => {
    expect(errorMessage(http(500, {}), 'Gagal.')).toBe('Gagal.')
  })
})
