import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import relasi from '@/pages/RelasiPage.vue?raw'

const css = readFileSync('src/style.css', 'utf8')

describe('tanpa gulir ke samping di layar sempit', () => {
  it('html dan body memotong luapan horizontal agar halaman tidak bergeser ke kanan', () => {
    expect(css).toMatch(/html\s*\{[^}]*overflow-x:\s*clip/)
    expect(css).toMatch(/body\s*\{[^}]*overflow-x:\s*clip/)
  })

  it('relasi tokoh: grid satu kolom boleh menyusut sehingga graf lebar tidak melebarkan halaman', () => {
    expect(relasi).toContain('grid-cols-[minmax(0,1fr)]')
    expect(relasi).toMatch(/<section class="card min-w-0 p-3 sm:p-5">/)
  })

  it('relasi tokoh: daftar hubungan tidak melebihi lebar layar', () => {
    expect(relasi).toMatch(/<section v-if="edges.length" class="min-w-0 space-y-3"/)
    expect(relasi).toMatch(/data-test="daftar-hubungan" class="card max-h-96 min-w-0[^"]*overflow-x-hidden/)
  })

  it('graf tetap bisa digeser di dalam kartunya sendiri', () => {
    expect(relasi).toMatch(/class="overflow-x-auto"/)
  })
})

describe('kontrol bab di Relasi tokoh pada layar sempit', () => {
  it('penggeser di atas dan tombol di baris bawah pada ponsel, berdampingan di layar lebar', () => {
    expect(relasi).toContain('flex flex-col gap-4 sm:flex-row')
    expect(relasi).toContain('grid grid-cols-[auto_auto_1fr] gap-2 sm:flex')
  })

  it('nama bab tidak lagi dipotong dengan elipsis', () => {
    expect(relasi).toMatch(/data-test="label-bab"/)
    expect(relasi).not.toMatch(/class="truncate text-sm text-ink" aria-live/)
  })
})
