import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import process from 'node:process'
import indexHtml from '../../../index.html?raw'

const sources = import.meta.glob('../../**/*.vue', { query: '?raw', import: 'default', eager: true })
const files = Object.entries(sources).filter(([path]) => !path.includes('__tests__'))
const named = (suffix) => files.find(([path]) => path.endsWith(suffix))?.[1] ?? ''

describe('audit tampilan mobile (lebar 390 px, dibaca dari kode)', () => {
  it('menemukan berkas komponen untuk diperiksa', () => {
    expect(files.length).toBeGreaterThan(30)
  })

  it('dokumen mengatur viewport perangkat', () => {
    expect(indexHtml).toMatch(/<meta[^>]+name="viewport"[^>]+width=device-width/)
  })

  it('tabel dengan lebar minimum selalu berada dalam pembungkus yang bisa digulir', () => {
    for (const [path, source] of files) {
      if (/min-w-\[[0-9.]+(px|rem)\]/.test(source) && source.includes('<table')) {
        expect(source, path).toContain('overflow-x-auto')
      }
    }
  })

  it('tidak ada lebar tetap yang melebihi layar kecil', () => {
    for (const [path, source] of files) {
      for (const [, value, unit] of source.matchAll(/[\s"]w-\[([0-9.]+)(px|rem)\]/g)) {
        const px = unit === 'rem' ? Number(value) * 16 : Number(value)
        expect(px, `${path}: w-[${value}${unit}]`).toBeLessThanOrEqual(360)
      }
    }
  })

  it('pop-up besar bisa digulir dan tidak lebih tinggi dari layar', () => {
    for (const name of ['SeriesDialog.vue', 'SeriesViewer.vue', 'UpgradeDialog.vue']) {
      const source = named(`/components/${name}`)
      expect(source, name).toContain('role="dialog"')
      expect(source, name).toContain('max-h-full')
      expect(source, name).toContain('overflow-y-auto')
      expect(source, name).toMatch(/px-4 py-6/)
    }
  })

  it('tabel invoice dibungkus overflow-x-auto', () => {
    expect(named('/pages/InvoicePage.vue')).toMatch(/<section class="overflow-x-auto">\s*<table class="w-full min-w-\[30rem\]/)
  })

  it('panel samping di layar kecil tidak melebihi 85% lebar layar', () => {
    expect(named('/pages/Sidebar.vue')).toContain('w-72 max-w-[85%]')
  })

  it('kisi admin dan kebijakan satu kolom di layar kecil', () => {
    const admin = named('/pages/AdminPage.vue')
    expect(admin).toContain('sm:grid-cols-2 lg:grid-cols-4')
    expect(admin).toContain('lg:grid-cols-3')
    expect(admin).toContain('lg:grid-cols-2')
    expect(named('/pages/KebijakanPrivasiPage.vue')).toContain('container-page max-w-3xl')
  })
})

describe('perbaikan tampilan HP (R50 butir 6)', () => {
  const drawers = files.filter(([path]) => path.endsWith('/pages/Sidebar.vue') || path.endsWith('/pages/SeriSidebar.vue'))

  it('menemukan kedua kerangka sidebar', () => {
    expect(drawers).toHaveLength(2)
  })

  it('tombol tutup menu tidak lagi melayang di atas isi menu', () => {
    for (const [path, source] of drawers) {
      expect(source, path).not.toMatch(/absolute top-3 right-3[^"]*"[^>]*aria-label="Tutup menu"/)
      expect(source, path).toContain('aria-label="Tutup menu"')
    }
  })

  it('menu geser disusun kolom: baris tombol tutup lalu isi menu yang mengisi sisa tinggi', () => {
    for (const [path, source] of drawers) {
      expect(source, path).toMatch(/<aside[^>]*flex-col/)
      expect(source, path).toContain('min-h-0 flex-1')
    }
  })

  it('judul halaman hasil boleh menyusut dan dipatahkan di mana saja', () => {
    const source = named('/pages/HasilAnalisisPage.vue')
    expect(source).toMatch(/<h1 class="min-w-0 flex-1[^"]*\[overflow-wrap:anywhere\]/)
  })
})

describe('ikon tanpa latar dan kursor tangan (R52 butir 9 dan 10)', () => {
  const css = readFileSync(resolve(process.cwd(), 'src/style.css'), 'utf-8')
  const TILE = /<span class="[^"]*place-items-center[^"]*rounded-(?:xl|2xl|lg)[^"]*bg-[^"]*"[^>]*>\s*<Icon/

  it('tidak ada ikon hiasan yang dibungkus kotak berlatar warna', () => {
    for (const [path, source] of files) expect(source, path).not.toMatch(TILE)
  })

  it('tombol berisi ikon saja memakai gaya icon-btn, bukan btn-quiet', () => {
    for (const suffix of ['/components/BookCard.vue', '/components/SeriesDialog.vue', '/pages/HasilAnalisisPage.vue']) {
      const source = named(suffix)
      expect(source, suffix).toContain('icon-btn')
    }
    expect(named('/components/BookCard.vue')).not.toMatch(/btn-quiet btn-sm ml-auto/)
    expect(named('/pages/HasilAnalisisPage.vue')).not.toMatch(/btn btn-quiet btn-sm mt-1/)
  })

  it('gaya icon-btn transparan dan berubah warna saat disorot', () => {
    const block = css.slice(css.indexOf('.icon-btn {'))
    const rule = block.slice(0, block.indexOf('}'))
    expect(rule).toContain('cursor-pointer')
    expect(rule).toContain('hover:text-navy')
    expect(rule).not.toMatch(/bg-/)
  })

  it('semua tombol, tautan, dan kontrol memakai kursor tangan secara global', () => {
    const rule = css.slice(css.indexOf("a[href],"), css.indexOf("cursor: pointer;") + "cursor: pointer;".length)
    for (const selector of ['a[href]', 'button:not(:disabled)', "[role='button']", 'select', "input[type='checkbox']", "input[type='range']"]) {
      expect(rule, selector).toContain(selector)
    }
  })

  it('bilah atas menu geser di HP menempel di atas saat digulir', () => {
    for (const suffix of ['/pages/Sidebar.vue', '/pages/SeriSidebar.vue']) {
      expect(named(suffix), suffix).toMatch(/data-test="mobile-bar" class="sticky top-0 z-30[^"]*lg:hidden"/)
    }
  })
})

