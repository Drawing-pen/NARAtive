import { expect, test } from '@playwright/test'

const card = (page) => page.locator('section[aria-label="Pilihan paket"] article').first()
const animationName = (locator) => locator.evaluate((el) => getComputedStyle(el).animationName)

test.describe('animasi', () => {
  test('kartu paket memakai animasi muncul bertahap', async ({ page }) => {
    await page.goto('/berlangganan')
    await expect(card(page)).toBeVisible()
    expect(await animationName(card(page))).toBe('reveal-up')
  })

  test('kartu paket tetap bisa terangkat saat disorot setelah animasi selesai', async ({ page }) => {
    await page.goto('/berlangganan')
    await page.waitForTimeout(1500)
    await card(page).hover()
    await page.waitForTimeout(400)
    const transform = await card(page).evaluate((el) => getComputedStyle(el).transform)
    expect(transform).not.toBe('none')
  })

  test('pengaturan kurangi gerak mematikan animasi', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/berlangganan')
    await expect(card(page)).toBeVisible()
    expect(await animationName(card(page))).toBe('none')
    await page.waitForTimeout(300)
    await card(page).hover()
    await page.waitForTimeout(400)
    expect(await card(page).evaluate((el) => getComputedStyle(el).transform)).toBe('none')
  })

  test('perpindahan halaman tidak membuat halaman kosong', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('link', { name: 'Berlangganan' }).first().click()
    await expect(page).toHaveURL(/\/berlangganan$/)
    await expect(card(page)).toBeVisible()
  })
})
