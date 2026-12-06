import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), put: vi.fn(), delete: vi.fn() },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))

import SensitivitasPage from '@/pages/SensitivitasPage.vue'
import { closeUpgrade, upgrade } from '@/lib/upgrade'

const STANDARD = { profanity: null, sexual: 0.5, violence: null }
const PROFILE = (o = {}) => ({ thresholds: STANDARD, standard: STANDARD, personal: false, editable: false, ...o })
const fail = (status, detail) => Object.assign(new Error('x'), { response: { status, data: { detail } } })

function serve({ profile = PROFILE(), doc = { id: 7, title: 'Buku Uji', status: 'done' }, profileError = null } = {}) {
  get.mockImplementation(async (url) => {
    if (url === '/sensitivity') {
      if (profileError) throw profileError
      return { data: profile }
    }
    if (url === '/documents/7') return { data: doc }
    if (url === '/documents/7/paragraphs') return { data: [] }
    throw new Error(`url tak terduga: ${url}`)
  })
}

async function open() {
  const w = mount(SensitivitasPage, {
    props: { id: '7' },
    global: {
      stubs: {
        Icon: true,
        TierChip: true,
        RouterLink: { template: '<a><slot /></a>' },
        TierLock: { props: ['tier', 'title', 'text'], template: '<div data-test="lock" :data-tier="tier"><b>{{ title }}</b><p>{{ text }}</p></div>' },
      },
    },
  })
  await flushPromises()
  return w
}

beforeEach(() => {
  get.mockReset()
  closeUpgrade()
  serve()
})

describe('dialog tingkatkan paket otomatis', () => {
  it('akun non-High langsung melihat dialog yang meminta High Tier', async () => {
    await open()
    expect(upgrade.open).toBe(true)
    expect(upgrade.tier).toBe('high')
    expect(upgrade.message).toContain('High Tier')
  })

  it('akun High tidak memicu dialog', async () => {
    serve({ profile: PROFILE({ editable: true }) })
    await open()
    expect(upgrade.open).toBe(false)
  })

  it('gagal memuat profil tidak memicu dialog', async () => {
    serve({ profileError: fail(500, 'rusak') })
    await open()
    expect(upgrade.open).toBe(false)
  })
})

describe('profil sensitivitas untuk akun non-High', () => {
  it('menampilkan kartu terkunci High Tier seperti halaman fitur lain', async () => {
    const w = await open()
    const lock = w.find('[data-test="lock"]')
    expect(lock.exists()).toBe(true)
    expect(lock.attributes('data-tier')).toBe('high')
    expect(lock.text()).toContain('Profil sensitivitas khusus High Tier')
    expect(lock.text()).toContain('Safe Mode standar')
  })

  it('tidak menampilkan pengaturan ambang, kotak centang, atau tombol simpan', async () => {
    const w = await open()
    expect(w.find('input[type="checkbox"]').exists()).toBe(false)
    expect(w.find('input[type="range"]').exists()).toBe(false)
    expect(w.text()).not.toContain('Simpan pengaturan')
    expect(w.text()).not.toContain('Atur kapan paragraf disamarkan')
  })

  it('tidak lagi memakai catatan kecil di atas pengaturan baca-saja', async () => {
    expect((await open()).text()).not.toContain('Khusus pengguna High Tier')
  })
})

describe('profil sensitivitas untuk akun High', () => {
  it('menampilkan pengaturan tanpa kartu terkunci', async () => {
    serve({ profile: PROFILE({ editable: true }) })
    const w = await open()
    expect(w.find('[data-test="lock"]').exists()).toBe(false)
    expect(w.text()).toContain('Atur kapan paragraf disamarkan')
    expect(w.findAll('input[type="checkbox"]').length).toBeGreaterThan(0)
  })

  it('tombol simpan dan buka mode baca tersedia', async () => {
    serve({ profile: PROFILE({ editable: true }) })
    const w = await open()
    expect(w.text()).toContain('Simpan pengaturan')
    expect(w.text()).toContain('Buka mode baca')
  })
})

describe('keadaan lain', () => {
  it('profil yang gagal dimuat menampilkan pesan dan tombol coba lagi, bukan kartu terkunci', async () => {
    serve({ profileError: fail(500, 'Gagal memuat profil.') })
    const w = await open()
    expect(w.find('[data-test="lock"]').exists()).toBe(false)
    expect(w.text()).toContain('Coba lagi')
  })
})
