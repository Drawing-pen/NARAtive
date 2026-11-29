import { describe, expect, it } from 'vitest'
import { PLAN_DETAILS } from '@/lib/content'

const plan = (key) => PLAN_DETAILS.find((p) => p.key === key)

describe('kartu paket sesuai fitur yang ada', () => {
  it('memuat tiga paket berurutan', () => {
    expect(PLAN_DETAILS.map((p) => p.key)).toEqual(['standard', 'middle', 'high'])
  })

  it('batas tiap paket sesuai ketentuan', () => {
    expect(plan('standard').limits).toEqual(['50 halaman per unggahan', '3 analisis per bulan', '3 e-book aktif'])
    expect(plan('middle').limits).toEqual(['300 halaman per unggahan', '15 analisis per bulan', '50 e-book aktif'])
    expect(plan('high').limits).toEqual(['Tanpa batas halaman', 'Tanpa batas analisis', 'Tanpa batas koleksi'])
  })

  it('Standard menyebut rating, mode baca Safe Mode, dan seri', () => {
    const text = plan('standard').features.join(' | ')
    expect(text).toContain('Rating dan rentang usia')
    expect(text).toContain('Mode baca dengan Safe Mode standar')
    expect(text).toContain('seri')
  })

  it('Middle menyebut rangkuman dan tokoh otomatis serta invoice ke email', () => {
    const text = plan('middle').features.join(' | ')
    expect(text).toContain('Rangkuman cerita otomatis per bab')
    expect(text).toContain('Deskripsi tokoh dan relasi antar tokoh otomatis')
    expect(text).toContain('Invoice PDF dikirim ke email')
  })

  it('High menyebut Buku Utuh, profil sensitivitas, unduh PDF, dan ganti foto', () => {
    const text = plan('high').features.join(' | ')
    expect(text).toContain('Buku Utuh')
    expect(text).toContain('Profil sensitivitas personal')
    expect(text).toContain('Unduh hasil analisis (PDF beranotasi)')
    expect(text).toContain('Ganti foto tokoh dan cover')
  })

  it('tiap paket di atasnya mewarisi paket di bawahnya', () => {
    expect(plan('middle').features[0]).toBe('Semua fitur Standard')
    expect(plan('high').features[0]).toBe('Semua fitur Middle')
  })

  it('tidak menjanjikan fitur yang tidak ada', () => {
    const all = PLAN_DETAILS.flatMap((p) => p.features).join(' ').toLowerCase()
    for (const word of ['ocr', 'api', 'prioritas', 'dukungan 24']) expect(all).not.toContain(word)
  })
})
