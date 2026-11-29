import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const access = vi.hoisted(() => ({ rank: 0 }))
const RANK = { free: 0, middle: 1, high: 2 }

vi.mock('@/lib/auth', () => ({
  auth: { user: { name: 'Rana', email: 'rana@example.com' } },
  hasTier: (minimum) => access.rank >= RANK[minimum],
  logout: vi.fn(),
}))
vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))

import Navbar from '@/components/Navbar.vue'

const DOC = { title: 'Buku Uji', status: 'done', rating: 'Teen', page_count: 20 }

function bar(props = {}) {
  return mount(Navbar, {
    props: { id: '3', doc: DOC, ...props },
    global: {
      stubs: {
        Icon: { props: ['icon'], template: '<i :data-icon="icon" />' },
        RatingBadge: true,
        TierChip: { props: ['tier'], template: '<span data-test="chip">{{ tier }}</span>' },
        UserAvatar: true,
        Logo: true,
        ContactButton: true,
        RouterLink: { props: ['to'], template: '<a><slot /></a>' },
      },
    },
  })
}

const item = (w, text) => w.findAll('a').find((a) => a.text().includes(text))
const locked = (w, text) => item(w, text).find('[data-test="tier-lock"]').exists()
const chip = (w, text) => item(w, text).find('[data-test="tier-chip"]')

beforeEach(() => {
  access.rank = 0
})

describe('menu buku: fitur yang butuh paket', () => {
  it('Standard: rangkuman, tokoh, dan relasi bergembok dengan lencana Middle', () => {
    const w = bar()
    for (const name of ['Rangkuman', 'Deskripsi tokoh', 'Relasi tokoh']) {
      expect(locked(w, name), name).toBe(true)
      expect(chip(w, name).text(), name).toBe('middle')
      expect(item(w, name).attributes('title'), name).toBe('Butuh paket Middle')
    }
  })

  it('Standard: profil sensitivitas bergembok dengan lencana High', () => {
    const w = bar()
    expect(locked(w, 'Profil sensitivitas')).toBe(true)
    expect(chip(w, 'Profil sensitivitas').text()).toBe('high')
    expect(item(w, 'Profil sensitivitas').attributes('title')).toBe('Butuh paket High')
  })

  it('mode baca dan hasil analisis terbuka untuk semua paket tanpa lencana', () => {
    const w = bar()
    for (const name of ['Mode baca', 'Hasil analisis']) {
      expect(item(w, name).find('[data-test="tier-chip"]').exists(), name).toBe(false)
      expect(locked(w, name), name).toBe(false)
      expect(item(w, name).attributes('title'), name).toBeUndefined()
    }
  })

  it('Middle: fitur Middle terbuka tetapi lencananya tetap menjelaskan paket yang dibutuhkan', () => {
    access.rank = 1
    const w = bar()
    for (const name of ['Rangkuman', 'Deskripsi tokoh', 'Relasi tokoh']) {
      expect(locked(w, name), name).toBe(false)
      expect(chip(w, name).text(), name).toBe('middle')
      expect(item(w, name).attributes('title'), name).toBeUndefined()
    }
  })

  it('Middle: profil sensitivitas masih bergembok', () => {
    access.rank = 1
    expect(locked(bar(), 'Profil sensitivitas')).toBe(true)
  })

  it('High: tidak ada gembok sama sekali', () => {
    access.rank = 2
    expect(bar().findAll('[data-test="tier-lock"]')).toHaveLength(0)
  })

  it('dokumen bukan novel tetap memakai gembok alasan lamanya, bukan gembok paket', () => {
    access.rank = 2
    const w = bar({ doc: { ...DOC, status: 'not_novel', rating: null } })
    expect(item(w, 'Rangkuman').find('[data-test="lock"]').exists()).toBe(true)
    expect(item(w, 'Rangkuman').find('[data-test="tier-lock"]').exists()).toBe(false)
    expect(item(w, 'Rangkuman').attributes('title')).toContain('bukan novel')
  })
})

describe('menu seri: semua fitur butuh High', () => {
  const series = (rank) => {
    access.rank = rank
    return bar({ series: true, doc: { title: 'Trilogi', status: 'done' } })
  }

  it('Middle melihat gembok dan lencana High pada seluruh menu seri', () => {
    const w = series(1)
    for (const name of ['Mode baca', 'Rangkuman', 'Deskripsi tokoh', 'Relasi tokoh']) {
      expect(locked(w, name), name).toBe(true)
      expect(chip(w, name).text(), name).toBe('high')
      expect(item(w, name).attributes('title'), name).toBe('Butuh paket High')
    }
  })

  it('High tidak melihat gembok tetapi lencana tetap ada', () => {
    const w = series(2)
    expect(w.findAll('[data-test="tier-lock"]')).toHaveLength(0)
    expect(w.findAll('[data-test="tier-chip"]')).toHaveLength(4)
  })

  it('menu seri tidak memuat profil sensitivitas', () => {
    expect(series(2).text()).not.toContain('Profil sensitivitas')
  })
})
