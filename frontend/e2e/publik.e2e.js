import { expect, test } from '@playwright/test'
import { API, signInAndWait } from './utils.js'

test.describe('halaman publik', () => {
  test('backend hidup', async ({ request }) => {
    const res = await request.get(`${API}/health`)
    expect(res.ok()).toBe(true)
    expect(await res.json()).toEqual({ status: 'ok' })
  })

  test('beranda terbuka untuk tamu dengan tombol Masuk', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('link', { name: 'Masuk' }).first()).toBeVisible()
    await expect(page.getByRole('link', { name: 'Berlangganan' }).first()).toBeVisible()
  })

  test('kebijakan privasi terbuka dari footer tanpa login dan memuat lima bagian', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('link', { name: 'Kebijakan privasi' }).click()
    await expect(page).toHaveURL(/\/kebijakan-privasi$/)
    await expect(page.getByRole('heading', { level: 1, name: 'Kebijakan privasi' })).toBeVisible()
    await expect(page.locator('[data-test="policy-section"]')).toHaveCount(5)
    await expect(page.locator('body')).not.toContainText(/OCR|scan/i)
  })

  test('halaman Berlangganan untuk tamu menampilkan tiga paket tanpa harga dan mengajak masuk', async ({ page }) => {
    await page.goto('/berlangganan')
    for (const name of ['Standard', 'Middle', 'High']) await expect(page.getByRole('heading', { name })).toBeVisible()
    await expect(page.getByText('Masuk untuk memilih paket').first()).toBeVisible()
    await expect(page.locator('body')).not.toContainText('29.000')
  })

  test('setelah masuk, halaman Berlangganan menampilkan harga paket', async ({ page }) => {
    await signInAndWait(page, 'standard@example.com')
    await page.goto('/berlangganan')
    await expect(page.locator('body')).toContainText('29.000')
    await expect(page.locator('body')).toContainText('59.000')
  })

  test('halaman yang tidak ada menampilkan pesan tidak ditemukan', async ({ page }) => {
    await page.goto('/halaman-ngawur')
    await expect(page.locator('body')).toContainText(/tidak ditemukan/i)
  })

  test('halaman terlindungi memaksa masuk dan membawa alamat tujuan', async ({ page }) => {
    for (const path of ['/koleksi', '/profil', '/admin']) {
      await page.goto(path)
      await expect(page).toHaveURL(/\/masuk\?next=/)
    }
  })
})
