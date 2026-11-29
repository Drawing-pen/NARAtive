import { expect, test } from '@playwright/test'
import { PASSWORD, codeOf, newUser, signIn, signInAndWait, unique, waitMail } from './utils.js'

async function startRegistration(page, name, email, password = PASSWORD) {
  await page.goto('/daftar')
  await page.locator('#nama').fill(name)
  await page.locator('#email').fill(email)
  await page.locator('#sandi').fill(password)
  await page.getByRole('button', { name: 'Kirim kode verifikasi' }).click()
}

test.describe('daftar, masuk, keluar', () => {
  test('daftar dengan kode dari email lalu masuk ke Koleksi kosong', async ({ page }) => {
    const email = `${unique('daftar')}@example.com`
    await startRegistration(page, 'Penguji Daftar', email)
    await expect(page.locator('#kode')).toBeVisible()
    const code = codeOf(await waitMail(email, 'Kode verifikasi'))
    await page.locator('#kode').fill(code)
    await page.getByRole('button', { name: 'Verifikasi dan daftar' }).click()
    await expect(page).toHaveURL(/\/koleksi$/)
    await expect(page.locator('body')).toContainText('Unggah e-book pertamamu')
  })

  test('kode verifikasi salah ditolak dengan pesan', async ({ page }) => {
    const email = `${unique('salah')}@example.com`
    await startRegistration(page, 'Penguji Salah', email)
    const real = codeOf(await waitMail(email, 'Kode verifikasi'))
    await page.locator('#kode').fill(real === '000000' ? '111111' : '000000')
    await page.getByRole('button', { name: 'Verifikasi dan daftar' }).click()
    await expect(page.getByText('Kode verifikasi salah.')).toBeVisible()
    await expect(page).toHaveURL(/\/daftar$/)
  })

  test('email yang sudah terdaftar ditolak', async ({ page }) => {
    await startRegistration(page, 'Penguji Ganda', 'standard@example.com')
    await expect(page.getByText('Email sudah terdaftar. Silakan masuk.')).toBeVisible()
  })

  test('isian tidak valid ditolak sebelum dikirim', async ({ page }) => {
    await startRegistration(page, 'Penguji', `${unique('pendek')}@example.com`, '1234567')
    await expect(page.locator('#kode')).toHaveCount(0)
    await expect(page.locator('[role=alert], .text-danger').first()).toBeVisible()
  })

  test('masuk dengan sandi salah memakai pesan umum', async ({ page }) => {
    await signIn(page, 'standard@example.com', 'bukan-sandiku')
    await expect(page.getByText('Email atau kata sandi salah.')).toBeVisible()
    await signIn(page, 'tidak.ada@example.com')
    await expect(page.getByText('Email atau kata sandi salah.')).toBeVisible()
  })

  test('masuk berhasil, halaman masuk dialihkan saat sudah login, lalu keluar', async ({ page }) => {
    await signInAndWait(page, 'standard@example.com')
    await page.goto('/masuk')
    await expect(page).toHaveURL(/\/koleksi$/)
    await page.getByText('Keluar', { exact: true }).first().click()
    await expect(page).toHaveURL(/\/$/)
    await page.goto('/koleksi')
    await expect(page).toHaveURL(/\/masuk/)
  })

  test('sesi yang dihapus mengembalikan ke halaman masuk', async ({ page }) => {
    await signInAndWait(page, 'standard@example.com')
    await page.evaluate(() => localStorage.clear())
    await page.goto('/koleksi')
    await expect(page).toHaveURL(/\/masuk/)
  })

  test('lupa kata sandi: kode lewat email lalu sandi baru berlaku', async ({ page, request }) => {
    const email = await newUser(request, 'lupa')
    await page.goto('/lupa-sandi')
    await page.locator('#email').fill(email)
    await page.getByRole('button', { name: 'Kirim kode' }).click()
    const code = codeOf(await waitMail(email, 'Atur ulang kata sandi'))
    await page.locator('#kode').fill(code)
    await page.locator('#sandi').fill('sandi-baru-456')
    await page.getByRole('button', { name: 'Atur ulang kata sandi' }).click()
    await expect(page).toHaveURL(/\/koleksi$/)
    await page.getByText('Keluar', { exact: true }).first().click()
    await signIn(page, email, PASSWORD)
    await expect(page.getByText('Email atau kata sandi salah.')).toBeVisible()
    await signInAndWait(page, email, 'sandi-baru-456')
  })
})
