import { beforeEach, describe, expect, it, vi } from 'vitest'

const put = vi.fn()
vi.mock('@/lib/api', () => ({ default: { put: (...args) => put(...args), post: vi.fn(), get: vi.fn(), delete: vi.fn() } }))

import { auth, changePassword } from '@/lib/auth'

const KEY = 'narative.auth'

beforeEach(() => {
  put.mockReset()
  localStorage.clear()
  auth.token = 'token-lama'
  auth.user = { id: 1, name: 'Rana', email: 'rana@example.com' }
})

describe('changePassword', () => {
  it('mengirim kata sandi lama dan baru', async () => {
    put.mockResolvedValue({ data: { access_token: 'token-baru', user: { id: 1, name: 'Rana', email: 'rana@example.com' } } })
    await changePassword('lama-123', 'baru-4567')
    expect(put).toHaveBeenCalledWith('/auth/me/password', { current_password: 'lama-123', new_password: 'baru-4567' })
  })

  it('memakai token baru dari server agar perangkat ini tetap masuk', async () => {
    put.mockResolvedValue({ data: { access_token: 'token-baru', user: { id: 1, name: 'Rana Baru', email: 'rana@example.com' } } })
    await changePassword('lama-123', 'baru-4567')
    expect(auth.token).toBe('token-baru')
    expect(auth.user.name).toBe('Rana Baru')
    expect(JSON.parse(localStorage.getItem(KEY))).toMatchObject({ token: 'token-baru' })
  })

  it('jawaban tanpa token tidak mengubah sesi', async () => {
    put.mockResolvedValue({ data: null })
    await changePassword('lama-123', 'baru-4567')
    expect(auth.token).toBe('token-lama')
  })

  it('galat dari server diteruskan dan sesi tidak berubah', async () => {
    put.mockRejectedValue(new Error('Kata sandi lama salah.'))
    await expect(changePassword('salah', 'baru-4567')).rejects.toThrow('Kata sandi lama salah.')
    expect(auth.token).toBe('token-lama')
  })
})
