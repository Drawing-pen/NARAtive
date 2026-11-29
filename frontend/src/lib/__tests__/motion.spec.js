import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import process from 'node:process'
import app from '@/App.vue?raw'
import koleksi from '@/pages/KoleksiPage.vue?raw'
import plans from '@/pages/BerlanggananPage.vue?raw'
import admin from '@/pages/AdminPage.vue?raw'
import privacy from '@/pages/KebijakanPrivasiPage.vue?raw'
import router from '@/router'

const css = readFileSync(resolve(process.cwd(), 'src/style.css'), 'utf8')
const reduced = css.slice(css.indexOf('@media (prefers-reduced-motion: reduce)'))

describe('gerak halus', () => {
  it('perpindahan halaman memudar lewat Transition pada RouterView', () => {
    expect(app).toMatch(/<RouterView v-slot="\{ Component \}">/)
    expect(app).toMatch(/<Transition name="page" mode="out-in">/)
    expect(css).toContain('.page-enter-active')
    expect(css).toContain('.page-enter-from')
    expect(css).toContain('.page-leave-to')
  })

  it('kelas reveal dan lift didefinisikan dan reveal tidak menahan transform sesudah selesai', () => {
    expect(css).toContain('@keyframes reveal-up')
    expect(css).toMatch(/\.reveal\s*\{[^}]*animation:[^;]*backwards/)
    expect(css).not.toMatch(/\.reveal\s*\{[^}]*\bboth\b/)
    expect(css).toMatch(/\.reveal\s*\{[^}]*animation-delay:\s*calc\(var\(--i, 0\)/)
    expect(css).toMatch(/\.lift:hover\s*\{[^}]*translateY/)
    expect(css).toMatch(/\.btn:active:not\(:disabled\)\s*\{[^}]*scale\(0\.97\)/)
  })

  it('semua gerak dimatikan untuk pengguna yang meminta gerak dikurangi', () => {
    expect(css).toContain('@media (prefers-reduced-motion: reduce)')
    expect(reduced).toMatch(/\.page-enter-active[\s\S]*transition:\s*none/)
    expect(reduced).toMatch(/\.reveal\s*\{\s*animation:\s*none/)
    expect(reduced).toMatch(/\.lift:hover[\s\S]*transform:\s*none/)
  })

  it('kartu buku, kartu paket, dan kartu admin memakai reveal bertahap dengan batas', () => {
    expect(koleksi).toMatch(/class="reveal" :style="\{ '--i': Math\.min\(i, 8\) \}"/)
    expect(koleksi).toMatch(/class="reveal" :style="\{ '--i': Math\.min\(groups\.length \+ i, 8\) \}"/)
    expect(plans).toMatch(/class="card lift reveal/)
    expect(plans).toMatch(/:style="\{ '--i': i \}"/)
    expect(admin).toMatch(/class="card reveal space-y-1 p-5" :style="\{ '--i': i \}"/)
  })
})

describe('kebijakan privasi di router', () => {
  const route = router.getRoutes().find((r) => r.name === 'privacy')

  it('terdaftar di /kebijakan-privasi', () => {
    expect(route?.path).toBe('/kebijakan-privasi')
  })

  it('terbuka tanpa login dan bukan khusus tamu atau admin', () => {
    expect(route.meta.requiresAuth).toBeUndefined()
    expect(route.meta.guest).toBeUndefined()
    expect(route.meta.requiresAdmin).toBeUndefined()
    expect(route.meta.bare).toBeUndefined()
  })

  it('halamannya berupa komponen yang dimuat malas', () => {
    expect(typeof route.components.default).toBe('function')
    expect(privacy).toContain('Kebijakan privasi')
  })
})
