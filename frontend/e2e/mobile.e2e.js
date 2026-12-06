import { expect, test } from '@playwright/test'
import { authOf, newPaid, newUser, seriesByApi, signInAndWait, tokenOf, uploadBook, uploadByApi } from './utils.js'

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

  test('mode baca Buku Utuh tampil dan tidak bergulir ke samping', async ({ page, request }) => {
    const email = await newPaid(request, 'high')
    const { id } = await seriesByApi(request, authOf(await tokenOf(request, email)), 'Seri Ponsel')
    await signInAndWait(page, email)
    await page.goto(`/seri/${id}/baca`)
    await expect(page.locator('[data-test="part-marker"]')).toContainText('Bagian 1 dari 2')
    await noHorizontalScroll(page, `/seri/${id}/baca`)
    await noHorizontalScroll(page, `/seri/${id}`)
  })

  test('relasi tokoh menampilkan graf tanpa melebarkan halaman', async ({ page, request }) => {
    const email = await newPaid(request, 'middle')
    const id = await uploadByApi(request, authOf(await tokenOf(request, email)), 'Relasi Ponsel')
    const characters = ['Rana', 'Ibu', 'Dimas'].map((name, i) => ({ id: i + 1, name, biodata: 'Tokoh uji.', mention_count: 5, aliases: null, has_photo: false }))
    const relations = [{ chapter: 1, a: 1, b: 2, type: 'family', weight: 4 }, { chapter: 1, a: 2, b: 3, type: 'friend', weight: 2 }]
    await page.route(`**/documents/${id}/characters`, (route) =>
      route.fulfill({
        status: 200,
        headers: { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization' },
        contentType: 'application/json',
        body: JSON.stringify({ status: 'done', progress: null, characters, relations }),
      }),
    )
    await signInAndWait(page, email)
    await page.goto(`/buku/${id}/relasi`)
    await expect(page.locator('svg[role="img"]').filter({ has: page.locator('line') }).first()).toBeVisible()
    await noHorizontalScroll(page, `/buku/${id}/relasi`)
  })
})
