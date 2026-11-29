import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const renameAccount = vi.fn()
const changePassword = vi.fn()
const deleteAccount = vi.fn()
const refreshUser = vi.fn()
const post = vi.fn()
const replace = vi.fn()
const push = vi.fn()
const route = { hash: '' }
const USER = { name: 'Rana', email: 'rana@example.com', created_at: '2026-10-01T08:00:00', tier: 'free' }

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args), post: (...args) => post(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))
vi.mock('@/lib/auth', async () => {
  const { reactive } = await import('vue')
  return {
  auth: reactive({ user: null }),
  renameAccount: (...args) => renameAccount(...args),
  changePassword: (...args) => changePassword(...args),
  deleteAccount: (...args) => deleteAccount(...args),
  refreshUser: (...args) => refreshUser(...args),
  }
})
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace, push }) }))

import { auth } from '@/lib/auth'
import ProfilPage from '@/pages/ProfilPage.vue'

const OVERVIEW = {
  tier: 'free',
  paid_tier: 'free',
  tier_expires_at: null,
  usage: { used: 2, monthly_limit: 3, extra_checks: 4, active_books: 1, max_active: 3, max_pages: 50, resets_at: '2026-11-01T00:00:00' },
  banks: ['bca'],
  provider: 'simulated',
}
const TX = (o = {}) => ({
  order_id: 'NAR-1-aaaa', kind: 'upgrade', plan: 'middle', quantity: 1, amount: 29000, bank: 'bca',
  status: 'paid', created_at: '2026-10-20T10:00:00', ...o,
})

function serve(overview = OVERVIEW, transactions = []) {
  get.mockImplementation(async (url) => {
    if (url === '/billing/overview') return { data: overview }
    if (url === '/billing/transactions') return { data: transactions }
    throw new Error(`url tak terduga: ${url}`)
  })
}

async function open() {
  const wrapper = mount(ProfilPage, {
    global: {
      stubs: {
        Icon: true,
        RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' },
      },
    },
  })
  await flushPromises()
  return wrapper
}

const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

beforeEach(() => {
  for (const fn of [get, post, renameAccount, changePassword, deleteAccount, refreshUser, replace, push]) fn.mockReset()
  route.hash = ''
  auth.user = { ...USER }
  serve()
})

describe('account information', () => {
  it('shows the name, email, and join date', async () => {
    const w = await open()
    expect(w.find('[data-test=name]').text()).toBe('Rana')
    expect(w.find('[data-test=email]').text()).toBe('rana@example.com')
    expect(w.text()).toContain('2026')
  })

  it('refreshes the saved user so older sessions get the join date', async () => {
    await open()
    expect(refreshUser).toHaveBeenCalled()
  })

  it('shows the plan and when it ends', async () => {
    serve({ ...OVERVIEW, tier: 'middle', paid_tier: 'middle', tier_expires_at: '2026-11-20T00:00:00' })
    const w = await open()
    expect(w.find('[data-test=plan-ends]').text()).toContain('Aktif sampai')
    serve()
    expect((await open()).find('[data-test=plan-ends]').text()).toBe('Gratis, tanpa masa berlaku')
  })

  it('shows an error when the data cannot be loaded', async () => {
    get.mockRejectedValue({ response: { data: { detail: 'Server error.' } } })
    const w = await open()
    expect(w.find('[role=alert]').text()).toContain('Server error.')
  })
})

describe('usage', () => {
  it('shows the remaining numbers', async () => {
    const w = await open()
    const text = w.find('[data-test=usage]').text()
    expect(w.find('[data-test=remaining-total]').text()).toBe('5')
    expect(w.find('[data-test=remaining-breakdown]').text()).toContain('1 dari paket + 4 analisis tambahan')
    expect(text).toContain('terpakai 2 dari 3')
    expect(w.find('[data-test=extra]').text()).toBe('4')
    expect(w.find('[data-test=books]').text()).toBe('1 / 3')
    expect(text).toContain('50 halaman')
  })

  it('shows unlimited for High', async () => {
    serve({ ...OVERVIEW, paid_tier: 'high', usage: { ...OVERVIEW.usage, monthly_limit: null, max_active: null, max_pages: null } })
    const w = await open()
    expect(w.find('[data-test=usage]').text()).toContain('tanpa batas')
    expect(w.find('[data-test=books]').text()).toBe('1')
    expect(w.find('[data-test=usage]').text()).toContain('Tanpa batas')
  })
})

describe('payment history', () => {
  it('says so when there are no transactions', async () => {
    const w = await open()
    expect(w.find('[data-test=no-history]').exists()).toBe(true)
  })

  it('lists transactions with their status', async () => {
    serve(OVERVIEW, [TX(), TX({ order_id: 'NAR-1-bbbb', kind: 'pay_per_check', plan: null, quantity: 3, amount: 15000, status: 'expired' })])
    const w = await open()
    const rows = w.findAll('[data-test=transaction]')
    expect(rows).toHaveLength(2)
    expect(rows[0].text()).toContain('Paket Middle')
    expect(rows[0].text()).toContain('Berhasil')
    expect(rows[1].text()).toContain('3 analisis tambahan')
    expect(rows[1].text()).toContain('Kedaluwarsa')
  })

  describe('checking a payment', () => {
    const ROWS = () => [
      TX({ order_id: 'NAR-1-expd', status: 'expired', provider: 'midtrans' }),
      TX({ order_id: 'NAR-1-wait', status: 'pending', provider: 'midtrans' }),
      TX({ order_id: 'NAR-1-paid', status: 'paid', provider: 'midtrans' }),
      TX({ order_id: 'NAR-1-sims', status: 'expired', provider: 'simulated' }),
      TX({ order_id: 'NAR-1-canc', status: 'cancelled', provider: 'midtrans' }),
      TX({ order_id: 'NAR-1-fail', status: 'failed', provider: 'midtrans' }),
    ]
    const row = (w, id) => w.findAll('[data-test=transaction]').find((r) => r.text().includes(id))
    const checkButton = (w, id) => row(w, id).findAll('button').find((b) => b.text().includes('Periksa status'))

    it('offers it on unsuccessful Midtrans orders only', async () => {
      serve(OVERVIEW, ROWS())
      const w = await open()
      for (const id of ['NAR-1-expd', 'NAR-1-wait', 'NAR-1-canc', 'NAR-1-fail']) expect(checkButton(w, id), id).toBeDefined()
      for (const id of ['NAR-1-paid', 'NAR-1-sims']) expect(checkButton(w, id), id).toBeUndefined()
    })

    it('keeps the continue button on pending orders next to it', async () => {
      serve(OVERVIEW, ROWS())
      const w = await open()
      const buttons = row(w, 'NAR-1-wait').findAll('button').map((b) => b.text())
      expect(buttons).toEqual(expect.arrayContaining(['Lanjutkan bayar', 'Periksa status']))
    })

    it('asks the server and shows the order as successful when it was paid', async () => {
      serve(OVERVIEW, ROWS())
      post.mockResolvedValue({ data: TX({ order_id: 'NAR-1-expd', status: 'paid', provider: 'midtrans' }) })
      const w = await open()
      await checkButton(w, 'NAR-1-expd').trigger('click')
      await flushPromises()
      expect(post).toHaveBeenCalledWith('/billing/transactions/NAR-1-expd/check')
      expect(row(w, 'NAR-1-expd').text()).toContain('Berhasil')
      expect(row(w, 'NAR-1-expd').text()).toContain('Lihat invoice')
      expect(w.find('[data-test=check-note]').text()).toBe('Pembayaran tercatat berhasil.')
      expect(refreshUser).toHaveBeenCalled()
    })

    it('says nothing was found and shows the order number to give to the admin', async () => {
      serve(OVERVIEW, ROWS())
      post.mockResolvedValue({ data: TX({ order_id: 'NAR-1-expd', status: 'expired', provider: 'midtrans' }) })
      const w = await open()
      await checkButton(w, 'NAR-1-expd').trigger('click')
      await flushPromises()
      const note = w.find('[data-test=check-note]').text()
      expect(note).toContain('Belum ada pembayaran yang terdeteksi untuk pesanan ini.')
      expect(note).toContain('hubungi admin dengan nomor pesanan NAR-1-expd')
      expect(row(w, 'NAR-1-expd').text()).toContain('Kedaluwarsa')
    })

    it('shows a failure message and lets the user try again', async () => {
      serve(OVERVIEW, ROWS())
      post.mockRejectedValue(new Error('mati'))
      const w = await open()
      await checkButton(w, 'NAR-1-expd').trigger('click')
      await flushPromises()
      expect(w.find('[data-test=check-note]').text()).toBe('Gagal memeriksa status. Coba lagi.')
      expect(checkButton(w, 'NAR-1-expd').attributes('disabled')).toBeUndefined()
    })

    it('locks the buttons while a check is running so there is one request at a time', async () => {
      serve(OVERVIEW, ROWS())
      let resolve
      post.mockReturnValue(new Promise((r) => (resolve = r)))
      const w = await open()
      await checkButton(w, 'NAR-1-expd').trigger('click')
      expect(checkButton(w, 'NAR-1-expd').attributes('disabled')).toBeDefined()
      await checkButton(w, 'NAR-1-canc').trigger('click')
      expect(post).toHaveBeenCalledTimes(1)
      resolve({ data: TX({ order_id: 'NAR-1-expd', status: 'expired', provider: 'midtrans' }) })
      await flushPromises()
    })

    it('clears the previous note when checking another order', async () => {
      serve(OVERVIEW, ROWS())
      post.mockRejectedValueOnce(new Error('mati')).mockResolvedValueOnce({ data: TX({ order_id: 'NAR-1-canc', status: 'cancelled', provider: 'midtrans' }) })
      const w = await open()
      await checkButton(w, 'NAR-1-expd').trigger('click')
      await flushPromises()
      await checkButton(w, 'NAR-1-canc').trigger('click')
      await flushPromises()
      expect(w.find('[data-test=check-note]').text()).toContain('Belum ada pembayaran yang terdeteksi')
    })

    it('does not mention OCR, scan, or images', async () => {
      serve(OVERVIEW, ROWS())
      const text = (await open()).text().toLowerCase()
      for (const word of ['ocr', 'scan', 'gambar']) expect(text).not.toContain(word)
    })
  })

  it('links to the invoice only for successful payments', async () => {
    serve(OVERVIEW, [
      TX(),
      TX({ order_id: 'NAR-1-bbbb', status: 'expired' }),
      TX({ order_id: 'NAR-1-cccc', status: 'pending' }),
      TX({ order_id: 'NAR-1-dddd', status: 'cancelled' }),
    ])
    const w = await open()
    const rows = w.findAll('[data-test=transaction]')
    const link = rows[0].findAll('a').find((a) => a.text().includes('Lihat invoice'))
    expect(JSON.parse(link.attributes('data-to'))).toEqual({ name: 'invoice', params: { orderId: 'NAR-1-aaaa' } })
    for (const row of rows.slice(1)) expect(row.text()).not.toContain('Lihat invoice')
  })

  it('offers to continue only pending payments and opens the payment page', async () => {
    serve(OVERVIEW, [TX(), TX({ order_id: 'NAR-1-wait', status: 'pending' })])
    const w = await open()
    expect(w.findAll('button').filter((b) => b.text().includes('Lanjutkan bayar'))).toHaveLength(1)
    expect(w.text()).toContain('1 menunggu')
    await button(w, 'Lanjutkan bayar').trigger('click')
    expect(push).toHaveBeenCalledWith({ name: 'order', params: { orderId: 'NAR-1-wait' } })
  })
})

describe('rename', () => {
  async function startEditing() {
    const w = await open()
    await w.find('[aria-label="Ubah nama"]').trigger('click')
    return w
  }

  it('saves the new name', async () => {
    renameAccount.mockResolvedValue()
    const w = await startEditing()
    await w.find('input[aria-label=Nama]').setValue('  Rana Baru ')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(renameAccount).toHaveBeenCalledWith('Rana Baru')
    expect(w.find('input[aria-label=Nama]').exists()).toBe(false)
  })

  it('refuses an empty name without calling the server', async () => {
    const w = await startEditing()
    await w.find('input[aria-label=Nama]').setValue('   ')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(renameAccount).not.toHaveBeenCalled()
    expect(w.text()).toContain('Nama tidak boleh kosong.')
  })

  it('shows the server message and stays in edit mode on failure', async () => {
    renameAccount.mockRejectedValue({ response: { data: { detail: 'Nama tidak valid.' } } })
    const w = await startEditing()
    await w.find('input[aria-label=Nama]').setValue('Baru')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('Nama tidak valid.')
    expect(w.find('input[aria-label=Nama]').exists()).toBe(true)
  })

  it('cancels without saving', async () => {
    const w = await startEditing()
    await button(w, 'Batal').trigger('click')
    expect(renameAccount).not.toHaveBeenCalled()
    expect(w.find('[data-test=name]').text()).toBe('Rana')
  })
})

describe('change password', () => {
  async function fill(w, current, next, again) {
    await w.find('#sandi-lama').setValue(current)
    await w.find('#sandi-baru').setValue(next)
    await w.find('#sandi-ulang').setValue(again)
    await w.find('#sandi-lama').element.form.dispatchEvent(new Event('submit'))
    await flushPromises()
  }

  it('sends the passwords and clears the fields', async () => {
    changePassword.mockResolvedValue()
    const w = await open()
    await fill(w, 'lama-12345', 'baru-123456', 'baru-123456')
    expect(changePassword).toHaveBeenCalledWith('lama-12345', 'baru-123456')
    expect(w.find('[role=status]').text()).toContain('berhasil')
    expect(w.find('#sandi-lama').element.value).toBe('')
  })

  it('refuses a short new password', async () => {
    const w = await open()
    await fill(w, 'lama-12345', 'pendek', 'pendek')
    expect(changePassword).not.toHaveBeenCalled()
    expect(w.text()).toContain('minimal 8 karakter')
  })

  it('refuses when the confirmation differs', async () => {
    const w = await open()
    await fill(w, 'lama-12345', 'baru-123456', 'baru-654321')
    expect(changePassword).not.toHaveBeenCalled()
    expect(w.text()).toContain('Konfirmasi kata sandi baru tidak sama.')
  })

  it('shows the server message when the current password is wrong', async () => {
    changePassword.mockRejectedValue({ response: { data: { detail: 'Kata sandi lama salah.' } } })
    const w = await open()
    await fill(w, 'salah-12345', 'baru-123456', 'baru-123456')
    expect(w.text()).toContain('Kata sandi lama salah.')
    expect(w.find('[role=status]').exists()).toBe(false)
  })
})

describe('delete account', () => {
  it('asks for the password before deleting anything', async () => {
    const w = await open()
    expect(w.find('#sandi-hapus').exists()).toBe(false)
    await button(w, 'Hapus akun saya').trigger('click')
    expect(w.find('#sandi-hapus').exists()).toBe(true)
    expect(button(w, 'Hapus permanen').element.disabled).toBe(false)
    expect(deleteAccount).not.toHaveBeenCalled()
  })

  it('menekan Hapus permanen tanpa kata sandi menampilkan pesan di kolomnya dan tidak memanggil server', async () => {
    const w = await open()
    await button(w, 'Hapus akun saya').trigger('click')
    await w.findAll('form').find((f) => f.find('#sandi-hapus').exists()).trigger('submit')
    expect(w.find('[data-test="error-sandi-hapus"]').text()).toBe('Masukkan kata sandimu untuk menghapus akun.')
    expect(w.find('#sandi-hapus').attributes('aria-invalid')).toBe('true')
    expect(deleteAccount).not.toHaveBeenCalled()
    await w.find('#sandi-hapus').setValue('x')
    expect(w.find('[data-test="error-sandi-hapus"]').exists()).toBe(false)
  })

  it('deletes and goes to the home page', async () => {
    deleteAccount.mockResolvedValue()
    const w = await open()
    await button(w, 'Hapus akun saya').trigger('click')
    await w.find('#sandi-hapus').setValue('sandi-uji-123')
    await w.find('#sandi-hapus').element.form.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(deleteAccount).toHaveBeenCalledWith('sandi-uji-123')
    expect(replace).toHaveBeenCalledWith({ name: 'home' })
  })

  it('stays on the page and shows the message when the password is wrong', async () => {
    deleteAccount.mockRejectedValue({ response: { data: { detail: 'Kata sandi salah.' } } })
    const w = await open()
    await button(w, 'Hapus akun saya').trigger('click')
    await w.find('#sandi-hapus').setValue('salah')
    await w.find('#sandi-hapus').element.form.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(w.text()).toContain('Kata sandi salah.')
    expect(replace).not.toHaveBeenCalled()
  })

  it('can be cancelled', async () => {
    const w = await open()
    await button(w, 'Hapus akun saya').trigger('click')
    await w.find('#sandi-hapus').setValue('abc')
    await button(w, 'Batal').trigger('click')
    expect(w.find('#sandi-hapus').exists()).toBe(false)
    expect(deleteAccount).not.toHaveBeenCalled()
  })
})

describe('kesalahan per kolom pada ganti kata sandi', () => {
  const passwordForm = (w) => w.findAll('form').find((f) => f.find('#sandi-lama').exists())

  it('semua kolom kosong: tiap kolom diberi pesan sendiri dan tombol tidak terkunci', async () => {
    const w = await open()
    const form = passwordForm(w)
    expect(form.find('button[type="submit"]').element.disabled).toBe(false)
    await form.trigger('submit')
    expect(w.find('[data-test="error-sandi-lama"]').text()).toBe('Kata sandi saat ini wajib diisi.')
    expect(w.find('[data-test="error-sandi-baru"]').text()).toBe('Kata sandi baru wajib diisi.')
    expect(w.find('[data-test="error-sandi-ulang"]').text()).toBe('Ulangi kata sandi baru.')
    expect(changePassword).not.toHaveBeenCalled()
  })

  it('kata sandi baru pendek dan konfirmasi berbeda ditandai di kolomnya masing-masing', async () => {
    const w = await open()
    await w.find('#sandi-lama').setValue('sandi-lama-1')
    await w.find('#sandi-baru').setValue('pendek')
    await w.find('#sandi-ulang').setValue('lain')
    await passwordForm(w).trigger('submit')
    expect(w.find('[data-test="error-sandi-baru"]').text()).toBe('Kata sandi baru minimal 8 karakter.')
    expect(w.find('[data-test="error-sandi-ulang"]').text()).toBe('Konfirmasi kata sandi baru tidak sama.')
    expect(w.find('[data-test="error-sandi-lama"]').exists()).toBe(false)
  })

  it('mengetik di kolom menghapus pesan kolom itu saja', async () => {
    const w = await open()
    await passwordForm(w).trigger('submit')
    await w.find('#sandi-lama').setValue('a')
    expect(w.find('[data-test="error-sandi-lama"]').exists()).toBe(false)
    expect(w.find('[data-test="error-sandi-baru"]').exists()).toBe(true)
  })
})

describe('batas waktu pembayaran di riwayat', () => {
  it('pesanan menunggu menampilkan batas waktu bayar', async () => {
    serve(OVERVIEW, [TX({ order_id: 'NAR-1-wait', status: 'pending', expires_at: '2026-10-21T10:00:00' })])
    const w = await open()
    expect(w.find('[data-test="pay-before"]').text()).toContain('Bayar sebelum')
    expect(w.find('[data-test="pay-before"]').text()).toContain('2026')
    expect(w.find('[data-test="expired-note"]').exists()).toBe(false)
  })

  it('pesanan kedaluwarsa dijelaskan bukan sebagai gagal dan menyarankan pesanan baru', async () => {
    serve(OVERVIEW, [TX({ order_id: 'NAR-1-expd', status: 'expired', expires_at: '2026-10-21T10:00:00' })])
    const w = await open()
    expect(w.find('[data-test="expired-note"]').text()).toBe('Batas waktu bayar terlewati. Buat pesanan baru bila masih ingin membeli.')
    expect(w.find('[data-test="transaction"]').text()).toContain('Kedaluwarsa')
    expect(w.find('[data-test="transaction"]').text()).not.toContain('Gagal')
    expect(w.find('[data-test="pay-before"]').exists()).toBe(false)
  })

  it('pesanan berhasil, gagal, dan dibatalkan tidak menampilkan keterangan batas waktu', async () => {
    serve(OVERVIEW, [
      TX({ order_id: 'NAR-1-paid', status: 'paid', expires_at: '2026-10-21T10:00:00' }),
      TX({ order_id: 'NAR-1-fail', status: 'failed', expires_at: '2026-10-21T10:00:00' }),
      TX({ order_id: 'NAR-1-canc', status: 'cancelled', expires_at: '2026-10-21T10:00:00' }),
    ])
    const w = await open()
    expect(w.find('[data-test="pay-before"]').exists()).toBe(false)
    expect(w.find('[data-test="expired-note"]').exists()).toBe(false)
  })

  it('pesanan menunggu tanpa data batas waktu tidak menampilkan baris kosong', async () => {
    serve(OVERVIEW, [TX({ order_id: 'NAR-1-wait', status: 'pending' })])
    expect((await open()).find('[data-test="pay-before"]').exists()).toBe(false)
  })
})

describe('kolom kata sandi dengan ikon mata', () => {
  const toggles = (w) => w.findAll('[data-test="toggle-visibility"]')

  it('tiga kolom ganti kata sandi masing-masing punya tombol tampilkan dan sembunyikan', async () => {
    const w = await open()
    expect(toggles(w)).toHaveLength(3)
    for (const id of ['sandi-lama', 'sandi-baru', 'sandi-ulang']) expect(w.find(`#${id}`).attributes('type')).toBe('password')
  })

  it('menekan ikon mata hanya menampilkan isi kolom miliknya', async () => {
    const w = await open()
    await toggles(w)[1].trigger('click')
    expect(w.find('#sandi-lama').attributes('type')).toBe('password')
    expect(w.find('#sandi-baru').attributes('type')).toBe('text')
    expect(w.find('#sandi-ulang').attributes('type')).toBe('password')
  })

  it('kolom konfirmasi hapus akun juga punya ikon mata', async () => {
    const w = await open()
    await button(w, 'Hapus akun saya').trigger('click')
    expect(toggles(w)).toHaveLength(4)
    await toggles(w)[3].trigger('click')
    expect(w.find('#sandi-hapus').attributes('type')).toBe('text')
  })

  it('berhasil mengganti kata sandi memakai nilai yang diketik dan mengosongkan kolom', async () => {
    changePassword.mockResolvedValue()
    const w = await open()
    await w.find('#sandi-lama').setValue('sandi-lama-1')
    await w.find('#sandi-baru').setValue('sandi-baru-22')
    await w.find('#sandi-ulang').setValue('sandi-baru-22')
    await w.findAll('form').find((f) => f.find('#sandi-lama').exists()).trigger('submit')
    await flushPromises()
    expect(changePassword).toHaveBeenCalledWith('sandi-lama-1', 'sandi-baru-22')
    expect(w.find('#sandi-lama').element.value).toBe('')
    expect(w.find('[role=status]').text()).toContain('Kata sandi berhasil diganti.')
  })
})

describe('hapus akun saat paket berbayar masih aktif', () => {
  const ACTIVE = { ...OVERVIEW, tier: 'middle', paid_tier: 'middle', tier_expires_at: '2026-12-20T00:00:00' }
  const openDelete = async (overview) => {
    serve(overview)
    const w = await open()
    await button(w, 'Hapus akun saya').trigger('click')
    return w
  }
  const form = (w) => w.findAll('form').find((f) => f.find('#sandi-hapus').exists())

  it('menampilkan peringatan dengan nama paket dan tanggal berakhir', async () => {
    const w = await openDelete(ACTIVE)
    const warning = w.find('[data-test="plan-warning"]')
    expect(warning.text()).toContain('Paket Middle aktif sampai')
    expect(warning.text()).toContain('2026')
    expect(warning.text()).toContain('hangus tanpa pengembalian dana')
  })

  it('tanpa mencentang pernyataan, penghapusan ditolak dengan pesan di kolomnya', async () => {
    const w = await openDelete(ACTIVE)
    await w.find('#sandi-hapus').setValue('sandi-uji-123')
    await form(w).trigger('submit')
    expect(w.find('[data-test="error-paham-hangus"]').text()).toBe('Centang dulu bahwa kamu paham paketmu hangus.')
    expect(deleteAccount).not.toHaveBeenCalled()
  })

  it('kedua kekurangan ditandai sekaligus', async () => {
    const w = await openDelete(ACTIVE)
    await form(w).trigger('submit')
    expect(w.find('[data-test="error-paham-hangus"]').exists()).toBe(true)
    expect(w.find('[data-test="error-sandi-hapus"]').exists()).toBe(true)
  })

  it('setelah mencentang dan mengisi kata sandi, akun dihapus', async () => {
    deleteAccount.mockResolvedValue()
    const w = await openDelete(ACTIVE)
    await w.find('[data-test="understand"]').setValue(true)
    await w.find('#sandi-hapus').setValue('sandi-uji-123')
    await form(w).trigger('submit')
    await flushPromises()
    expect(deleteAccount).toHaveBeenCalledWith('sandi-uji-123')
  })

  it('mencentang menghapus pesan kesalahannya', async () => {
    const w = await openDelete(ACTIVE)
    await form(w).trigger('submit')
    await w.find('[data-test="understand"]').setValue(true)
    expect(w.find('[data-test="error-paham-hangus"]').exists()).toBe(false)
  })

  it('akun Standard tidak melihat peringatan dan tidak perlu mencentang apa pun', async () => {
    deleteAccount.mockResolvedValue()
    const w = await openDelete(OVERVIEW)
    expect(w.find('[data-test="plan-warning"]').exists()).toBe(false)
    await w.find('#sandi-hapus').setValue('sandi-uji-123')
    await form(w).trigger('submit')
    await flushPromises()
    expect(deleteAccount).toHaveBeenCalled()
  })

  it('paket yang sudah kedaluwarsa dianggap Standard sehingga tidak ada peringatan', async () => {
    const w = await openDelete({ ...OVERVIEW, tier: 'middle', paid_tier: 'free', tier_expires_at: '2026-10-01T00:00:00' })
    expect(w.find('[data-test="plan-warning"]').exists()).toBe(false)
  })

  it('membatalkan lalu membuka lagi mengosongkan pernyataan', async () => {
    const w = await openDelete(ACTIVE)
    await w.find('[data-test="understand"]').setValue(true)
    await button(w, 'Batal').trigger('click')
    await button(w, 'Hapus akun saya').trigger('click')
    expect(w.find('[data-test="understand"]').element.checked).toBe(false)
  })
})
