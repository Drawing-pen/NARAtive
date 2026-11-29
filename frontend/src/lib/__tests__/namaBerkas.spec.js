import { describe, expect, it } from 'vitest'
import { safeFileName } from '@/lib/content'

describe('safeFileName', () => {
  it('judul biasa tidak berubah', () => {
    expect(safeFileName('Bulan Bagian Satu')).toBe('Bulan Bagian Satu')
  })

  it('simbol yang dilarang sistem berkas diganti garis bawah', () => {
    expect(safeFileName('Judul: "Aneh"/Uji?')).toBe('Judul_ _Aneh__Uji_')
  })

  it.each(['\\', '/', ':', '*', '?', '"', '<', '>', '|'])('karakter %s diganti', (c) => {
    expect(safeFileName(`a${c}b`)).toBe('a_b')
  })

  it('huruf dan angka dari bahasa lain tetap dipertahankan', () => {
    expect(safeFileName('Café Müller 2026')).toBe('Café Müller 2026')
    expect(safeFileName('日本語のタイトル')).toBe('日本語のタイトル')
  })

  it('tanda hubung dan garis bawah tetap', () => {
    expect(safeFileName('Seri-Satu_Bagian')).toBe('Seri-Satu_Bagian')
  })

  it('titik dan koma diganti karena bisa mengaburkan ekstensi', () => {
    expect(safeFileName('a.b,c')).toBe('a_b_c')
  })

  it('spasi di tepi dibuang', () => {
    expect(safeFileName('   Judul   ')).toBe('Judul')
  })

  it('dipotong sampai 80 karakter', () => {
    expect(safeFileName('x'.repeat(200))).toHaveLength(80)
  })

  it('judul kosong atau hanya spasi memakai nama hasil', () => {
    expect(safeFileName('')).toBe('hasil')
    expect(safeFileName('    ')).toBe('hasil')
    expect(safeFileName(null)).toBe('hasil')
    expect(safeFileName(undefined)).toBe('hasil')
  })

  it('judul berisi hanya simbol menjadi garis bawah, bukan kosong', () => {
    expect(safeFileName('???')).toBe('___')
  })

  it('hasilnya sama dengan aturan di server', () => {
    const server = (title) => [...title].map((c) => (/[\p{L}\p{N} _-]/u.test(c) ? c : '_')).join('').trim().slice(0, 80) || 'hasil'
    for (const title of ['Judul: "Aneh"/Uji?', 'a.b', '  x  ', 'Rana & Seli']) expect(safeFileName(title)).toBe(server(title))
  })
})
