import { expect, test } from '@playwright/test'
import { Buffer } from 'node:buffer'
import { readFileSync } from 'node:fs'
import { API, PASSWORD, authOf, newPaid, newUser, seriesByApi, signIn, signInAndWait, tokenOf, uploadBook, uploadByApi } from './utils.js'

async function account(request, plan) {
  const email = plan ? await newPaid(request, plan) : await newUser(request, 'fitur')
  return { email, headers: authOf(await tokenOf(request, email)) }
}

async function pdfFrom(page, action) {
  const waiting = page.waitForEvent('download')
  await action()
  const download = await waiting
  return { name: download.suggestedFilename(), bytes: readFileSync(await download.path()) }
}

test.describe('Buku Utuh dan seri', () => {
  test('High mengunduh PDF gabungan dari tombol di halaman Buku Utuh', async ({ page, request }) => {
    const { email, headers } = await account(request, 'high')
    const { id } = await seriesByApi(request, headers, 'Seri Unduh')
    await signInAndWait(page, email)
    await page.goto(`/seri/${id}`)
    const file = await pdfFrom(page, () => page.locator('[data-test="export"]').click())
    expect(file.name).toBe('NARAtive - Seri Unduh.pdf')
    expect(file.bytes.subarray(0, 4).toString()).toBe('%PDF')
  })

  test('kartu seri memuat rating dan usia untuk High', async ({ page, request }) => {
    const { email, headers } = await account(request, 'high')
    await seriesByApi(request, headers, 'Seri Berating')
    await signInAndWait(page, email)
    await expect(page.locator('[data-test="series-rating"]')).toBeVisible()
    await expect(page.locator('[data-test="series-age"]')).toHaveText('21+')
  })

  test('kartu seri Middle tidak memuat rating gabungan', async ({ page, request }) => {
    const { email, headers } = await account(request, 'middle')
    await seriesByApi(request, headers, 'Seri Middle')
    await signInAndWait(page, email)
    await expect(page.getByText('Seri Middle', { exact: true }).first()).toBeVisible()
    await expect(page.locator('[data-test="series-rating"]')).toHaveCount(0)
  })

  test('seri dibuat lewat dialog di Koleksi', async ({ page, request }) => {
    const { email, headers } = await account(request)
    await uploadByApi(request, headers, 'Dialog satu')
    await uploadByApi(request, headers, 'Dialog dua')
    await signInAndWait(page, email)
    await page.getByRole('button', { name: 'Buat seri dari beberapa e-book' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.locator('#nama-seri').fill('Seri Dari Dialog')
    await dialog.getByRole('button', { name: 'Tambahkan Dialog satu' }).click()
    await dialog.getByRole('button', { name: 'Tambahkan Dialog dua' }).click()
    await dialog.getByRole('button', { name: 'Simpan seri' }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(page.getByText('Seri Dari Dialog').first()).toBeVisible()
    const list = await (await request.get(`${API}/collections`, { headers })).json()
    expect(list).toHaveLength(1)
    expect(list[0].document_ids).toHaveLength(2)
  })
})

test.describe('rating, unduhan, dan hasil otomatis', () => {
  test('buku satu paragraf bermuatan seksual dinilai Mature', async ({ page, request }) => {
    const { email, headers } = await account(request)
    const id = await uploadByApi(request, headers, 'Pendek', 'pendek.epub')
    const doc = await (await request.get(`${API}/documents/${id}`, { headers })).json()
    expect(doc.rating).toBe('Mature')
    await signInAndWait(page, email)
    await page.goto(`/buku/${id}`)
    await expect(page.locator('body')).toContainText('Mature')
  })

  test('High mengunduh PDF hasil analisis satu buku', async ({ page, request }) => {
    const { email, headers } = await account(request, 'high')
    const id = await uploadByApi(request, headers, 'Unduh Tunggal')
    await signInAndWait(page, email)
    await page.goto(`/buku/${id}`)
    const file = await pdfFrom(page, () => page.getByRole('button', { name: 'Unduh hasil (PDF)' }).click())
    expect(file.name).toBe('NARAtive - Unduh Tunggal.pdf')
    expect(file.bytes.subarray(0, 4).toString()).toBe('%PDF')
  })

  test('Middle mendapat rangkuman dan deteksi tokoh otomatis setelah analisis', async ({ request }) => {
    const { headers } = await account(request, 'middle')
    const id = await uploadByApi(request, headers, 'Otomatis')
    await expect
      .poll(async () => (await (await request.get(`${API}/documents/${id}/summary`, { headers })).json()).status, { timeout: 60_000 })
      .toBe('done')
    await expect
      .poll(async () => (await (await request.get(`${API}/documents/${id}/characters`, { headers })).json()).status, { timeout: 60_000 })
      .not.toBeNull()
  })
})

test.describe('paket, pembayaran, dan kuota', () => {
  test('halaman bayar menghitung mundur 15 menit', async ({ page, request }) => {
    const { email } = await account(request)
    await signInAndWait(page, email)
    await page.goto('/bayar?paket=middle')
    await expect(page.locator('[data-test="countdown"]').first()).toHaveText(/^00:1(5:00|4:[0-5]\d)$/, { timeout: 30_000 })
  })

  test('akun non-High yang membuka Profil sensitivitas langsung melihat dialog paket', async ({ page, request }) => {
    const { email, headers } = await account(request)
    const id = await uploadByApi(request, headers, 'Sensitif')
    await signInAndWait(page, email)
    await page.goto(`/buku/${id}/sensitivitas`)
    const dialog = page.locator('[data-test="backdrop"]')
    await expect(dialog).toBeVisible()
    await expect(dialog).toContainText('Fitur ini khusus pengguna High Tier.')
  })

  test('membatalkan analisis mengembalikan kuota', async ({ page, request }) => {
    const { email } = await account(request)
    await signInAndWait(page, email)
    const remaining = page.locator('[data-test="quota-remaining"]')
    await expect(remaining).toBeVisible()
    const before = await remaining.innerText()
    await uploadBook(page, 'lambat.epub')
    await page.getByRole('button', { name: 'Batalkan analisis lambat' }).click()
    await page.getByRole('button', { name: 'Ya, batalkan' }).click()
    await expect(page.getByRole('button', { name: 'Batalkan analisis lambat' })).toHaveCount(0)
    await expect(remaining).toHaveText(before)
  })

  test('analisis keempat akun Standard ditolak karena kuota habis', async ({ page, request }) => {
    const { email, headers } = await account(request)
    const first = await uploadByApi(request, headers, 'Kuota satu')
    await uploadByApi(request, headers, 'Kuota dua')
    await uploadByApi(request, headers, 'Kuota tiga')
    expect((await request.delete(`${API}/documents/${first}`, { headers })).ok()).toBe(true)
    await signInAndWait(page, email)
    await uploadBook(page, 'novel.epub')
    await expect(page.getByText(/Kuota analisis bulan ini habis/).first()).toBeVisible({ timeout: 30_000 })
  })

  test('berkas lebih dari 10 MB ditolak', async ({ page, request }) => {
    const { email, headers } = await account(request)
    await signInAndWait(page, email)
    await page.locator('input[type=file]').setInputFiles({ name: 'besar.pdf', mimeType: 'application/pdf', buffer: Buffer.alloc(10 * 1024 * 1024 + 1) })
    await expect(page.getByText(/terlalu besar|maksimal 10 MB/i).first()).toBeVisible({ timeout: 30_000 })
    expect(await (await request.get(`${API}/documents`, { headers })).json()).toHaveLength(0)
  })
})

test.describe('akun dan pengaturan', () => {
  test('mengganti kata sandi mengakhiri sesi di perangkat lain', async ({ page, browser, request }) => {
    const { email } = await account(request)
    await signInAndWait(page, email)
    const other = await browser.newContext()
    const otherPage = await other.newPage()
    await signInAndWait(otherPage, email)
    await page.waitForTimeout(1500)
    await page.goto('/profil')
    await page.locator('#sandi-lama').fill(PASSWORD)
    await page.locator('#sandi-baru').fill('sandi-baru-789')
    await page.locator('#sandi-ulang').fill('sandi-baru-789')
    await page.getByRole('button', { name: 'Simpan kata sandi' }).click()
    await expect.poll(async () => (await request.post(`${API}/auth/login`, { data: { email, password: 'sandi-baru-789' } })).status()).toBe(200)
    await otherPage.goto('/profil')
    await expect(otherPage).toHaveURL(/\/masuk/)
    await page.reload()
    await expect(page).toHaveURL(/\/profil$/)
    await other.close()
  })

  test('High mengubah profil sensitivitas dan mode baca ikut menyamarkan kekerasan', async ({ page, request }) => {
    const { email, headers } = await account(request, 'high')
    const id = await uploadByApi(request, headers, 'Ambang')
    await signInAndWait(page, email)
    await page.goto(`/buku/${id}/sensitivitas`)
    await page.locator('section[aria-label="Ambang batas per jenis konten"] input[type=checkbox]').nth(2).check()
    await page.getByRole('button', { name: 'Simpan pengaturan' }).click()
    await expect(page.getByText(/Pengaturan tersimpan/)).toBeVisible()
    await page.goto(`/buku/${id}/baca`)
    await page.getByRole('button', { name: 'Bab berikutnya' }).first().click()
    await expect(page.getByLabel(/Ketuk untuk menampilkan/)).toHaveCount(3)
  })

  test('akun yang dihapus tidak bisa masuk lagi', async ({ page, request }) => {
    const { email } = await account(request)
    await signInAndWait(page, email)
    await page.goto('/profil')
    await page.getByRole('button', { name: 'Hapus akun saya' }).click()
    await page.locator('#sandi-hapus').fill(PASSWORD)
    await page.getByRole('button', { name: 'Hapus permanen' }).click()
    await expect(page).not.toHaveURL(/\/profil/)
    expect((await request.post(`${API}/auth/login`, { data: { email, password: PASSWORD } })).status()).toBe(401)
    await signIn(page, email)
    await expect(page).toHaveURL(/\/masuk/)
  })
})
