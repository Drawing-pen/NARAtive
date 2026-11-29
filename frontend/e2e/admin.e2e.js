import { expect, test } from '@playwright/test'
import { API, CRON_SECRET, PASSWORD, newUser, signIn, signInAndWait, waitMail } from './utils.js'

test.describe('panel admin', () => {
  test('pengguna biasa dialihkan dari /admin dan tidak melihat tautan Admin', async ({ page }) => {
    await signInAndWait(page, 'standard@example.com')
    await expect(page.getByRole('link', { name: 'Admin', exact: true })).toHaveCount(0)
    await page.goto('/admin')
    await expect(page).not.toHaveURL(/\/admin$/)
  })

  test('dasbor tampil tanpa data pribadi dan filter periode berfungsi', async ({ page }) => {
    await signInAndWait(page, 'admin@example.com')
    await page.goto('/admin')
    await expect(page.getByRole('heading', { level: 1, name: 'Pantauan sistem' })).toBeVisible()
    await expect(page.locator('body')).toContainText('Total akun pengguna')
    const html = await page.content()
    expect(html).not.toContain('standard@example.com')
    const year = String(new Date().getFullYear())
    await page.locator('#periode-tahun').selectOption(year)
    await expect(page.locator('body')).toContainText(`Tahun ${year}`)
    await page.locator('#periode-bulan').selectOption('1')
    await expect(page.locator('body')).toContainText(/Januari/)
    await page.locator('#periode-tahun').selectOption('')
    await expect(page.locator('body')).toContainText('30 hari terakhir')
  })

  test('kelola akun: cari tersamarkan, tangguhkan, tidak bisa masuk, aktifkan kembali, log tercatat', async ({ page, browser, request }) => {
    const victim = await newUser(request, 'korban')
    await signInAndWait(page, 'admin@example.com')
    await page.goto('/admin')

    await page.locator('#cari-akun').fill(victim.slice(0, 6))
    await page.getByRole('button', { name: 'Cari', exact: true }).click()
    await expect(page.locator('[data-test="account-error"]')).toHaveText('Akun tidak ditemukan.')

    await page.locator('#cari-akun').fill(victim)
    await page.getByRole('button', { name: 'Cari', exact: true }).click()
    const masked = page.locator('[data-test="account-masked-email"]')
    await expect(masked).toContainText('***')
    expect(await masked.textContent()).not.toBe(victim)
    await expect(page.locator('[data-test="account-status"]')).toHaveText('Aktif')

    const suspend = page.locator('[data-test="suspend"]')
    await expect(suspend).toBeDisabled()
    await page.locator('#alasan-akun').fill('abcd')
    await expect(suspend).toBeDisabled()
    await page.locator('#alasan-akun').fill('Uji penangguhan akun')
    await expect(suspend).toBeEnabled()
    await suspend.click()
    await expect(page.locator('[data-test="account-notice"]')).toContainText('ditangguhkan')
    await expect(page.locator('[data-test="account-status"]')).toHaveText('Ditangguhkan')

    const mail = await waitMail(victim, 'Akunmu di NARAtive ditangguhkan')
    expect(mail.body).toContain('Uji penangguhan akun')

    const other = await browser.newContext()
    const otherPage = await other.newPage()
    await signIn(otherPage, victim)
    await expect(otherPage.getByText('Akun ditangguhkan. Hubungi pengelola untuk bantuan.')).toBeVisible()
    await signIn(otherPage, victim, 'sandi-salah-123')
    await expect(otherPage.getByText('Email atau kata sandi salah.')).toBeVisible()

    await page.locator('[data-test="reactivate"]').click()
    await expect(page.locator('[data-test="account-status"]')).toHaveText('Aktif')
    await waitMail(victim, 'Akunmu di NARAtive aktif kembali')
    await signInAndWait(otherPage, victim)
    await other.close()

    const rows = page.locator('[data-test="audit-row"]')
    await expect(rows).toHaveCount(2)
    await expect(rows.first()).toContainText('Diaktifkan kembali')
    await expect(rows.nth(1)).toContainText('Uji penangguhan akun')
    expect(await rows.first().textContent()).not.toContain(victim)
  })

  test('akun admin tidak bisa ditangguhkan', async ({ page }) => {
    await signInAndWait(page, 'admin@example.com')
    await page.goto('/admin')
    await page.locator('#cari-akun').fill('admin@example.com')
    await page.getByRole('button', { name: 'Cari', exact: true }).click()
    await expect(page.locator('[data-test="account-admin"]')).toHaveText('Akun admin tidak bisa ditangguhkan.')
    await expect(page.locator('[data-test="suspend"]')).toHaveCount(0)
  })

  test('endpoint admin ditolak di server untuk pengguna biasa', async ({ request }) => {
    const login = await request.post(`${API}/auth/login`, { data: { email: 'standard@example.com', password: PASSWORD } })
    const { access_token: token } = await login.json()
    const res = await request.get(`${API}/admin/overview`, { headers: { Authorization: `Bearer ${token}` } })
    expect(res.status()).toBe(403)
  })
})

test.describe('penjadwal harian', () => {
  test('tanpa rahasia atau rahasia salah ditolak, rahasia benar menjawab angka', async ({ request }) => {
    expect((await request.post(`${API}/internal/daily`)).status()).toBe(403)
    expect((await request.post(`${API}/internal/daily`, { headers: { 'X-Cron-Secret': 'salah' } })).status()).toBe(403)
    const ok = await request.post(`${API}/internal/daily`, { headers: { 'X-Cron-Secret': CRON_SECRET } })
    expect(ok.status()).toBe(200)
    expect(Object.keys(await ok.json()).sort()).toEqual(['expired_notices_sent', 'payments_checked', 'payments_paid', 'reminders_sent'])
  })

  test('GET tidak diizinkan', async ({ request }) => {
    expect((await request.get(`${API}/internal/daily`, { headers: { 'X-Cron-Secret': CRON_SECRET } })).status()).toBe(405)
  })
})
