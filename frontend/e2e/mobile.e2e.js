import { expect, test } from '@playwright/test'
import { newUser, signInAndWait, uploadBook } from './utils.js'

async function noHorizontalScroll(page, path) {
  await page.goto(path)
  await page.waitForLoadState('networkidle')
  const { scrollWidth, innerWidth } = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }))
  expect(scrollWidth, `${path} melebar ke samping (${scrollWidth} > ${innerWidth})`).toBeLessThanOrEqual(innerWidth + 1)
}

test.describe('tampilan mobile 390 px', () => {
  test('halaman publik tidak bergulir ke samping', async ({ page }) => {
    for (const path of ['/', '/masuk', '/daftar', '/lupa-sandi', '/berlangganan', '/kebijakan-privasi']) {
      await noHorizontalScroll(page, path)
    }
  })

  test('halaman setelah masuk, hasil analisis, dan mode baca tidak bergulir ke samping', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'ponsel'))
    await noHorizontalScroll(page, '/koleksi')
    await noHorizontalScroll(page, '/profil')
    await uploadBook(page, 'novel.epub')
    await expect(page.getByText('Selesai dianalisis')).toBeVisible({ timeout: 60_000 })
    await noHorizontalScroll(page, '/koleksi')
    await page.getByRole('link', { name: 'Hasil' }).click()
    await expect(page).toHaveURL(/\/buku\/\d+$/)
    await noHorizontalScroll(page, page.url())
    await noHorizontalScroll(page, `${page.url()}/baca`)
  })

  test('halaman bayar dan invoice tidak bergulir ke samping', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'bayarhp'))
    await page.goto('/bayar?paket=middle')
    await expect(page.getByRole('button', { name: 'Simulasikan pembayaran berhasil' })).toBeVisible({ timeout: 30_000 })
    await noHorizontalScroll(page, page.url())
  })

  test('dasbor admin tidak bergulir ke samping', async ({ page }) => {
    await signInAndWait(page, 'admin@example.com')
    await noHorizontalScroll(page, '/admin')
  })
})
