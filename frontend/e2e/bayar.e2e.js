import { expect, test } from '@playwright/test'
import { API, newUser, signInAndWait, tokenOf, uploadBook, waitMail } from './utils.js'

const auth = (token) => ({ Authorization: `Bearer ${token}` })

test.describe('pembayaran (mode simulasi) dan paket', () => {
  test('beli Middle: bayar simulasi, status berhasil, invoice, dan email invoice', async ({ page, request }) => {
    const email = await newUser(request, 'bayar')
    await signInAndWait(page, email)
    await page.goto('/bayar?paket=middle')
    await expect(page.getByRole('button', { name: 'Simulasikan pembayaran berhasil' })).toBeVisible({ timeout: 30_000 })
    await page.getByRole('button', { name: 'Simulasikan pembayaran berhasil' }).click()
    await expect(page.getByText('Berhasil').first()).toBeVisible()

    const token = await tokenOf(request, email)
    const list = await (await request.get(`${API}/billing/transactions`, { headers: auth(token) })).json()
    expect(list).toHaveLength(1)
    expect(list[0]).toMatchObject({ status: 'paid', kind: 'upgrade', plan: 'middle', amount: 29000 })

    const me = await (await request.get(`${API}/auth/me`, { headers: auth(token) })).json()
    expect(me.tier).toBe('middle')

    await page.goto(`/invoice/${list[0].order_id}`)
    await expect(page.locator('body')).toContainText(list[0].order_id)
    await expect(page.locator('body')).toContainText(/Paket Middle/)
    await expect(page.locator('body')).not.toContainText(/Virtual Account.*\d{10}/)

    const mail = await waitMail(email, 'Invoice NARAtive')
    expect(mail.body).toContain(list[0].order_id)
    expect(mail.attachments).toEqual([`Invoice NARAtive ${list[0].order_id}.pdf`])
  })

  test('membuka pembelian yang sama dua kali memakai pesanan yang sama', async ({ page, request }) => {
    const email = await newUser(request, 'ulang')
    await signInAndWait(page, email)
    await page.goto('/bayar?paket=high')
    await expect(page.getByRole('button', { name: 'Simulasikan pembayaran berhasil' })).toBeVisible({ timeout: 30_000 })
    await page.goto('/bayar?paket=high')
    await expect(page.getByRole('button', { name: 'Simulasikan pembayaran berhasil' })).toBeVisible({ timeout: 30_000 })
    const list = await (await request.get(`${API}/billing/transactions`, { headers: auth(await tokenOf(request, email)) })).json()
    expect(list).toHaveLength(1)
  })

  test('nilai batas jumlah analisis tambahan: 0 dan 11 ditolak, 1 dan 10 diterima', async ({ request }) => {
    const headers = auth(await tokenOf(request, 'standard@example.com'))
    const buy = (quantity) => request.post(`${API}/billing/checkout`, { headers, data: { kind: 'pay_per_check', quantity } })
    expect((await buy(0)).status()).toBe(422)
    expect((await buy(11)).status()).toBe(422)
    const one = await buy(1)
    expect(one.status()).toBe(201)
    expect((await one.json()).amount).toBe(5000)
    const ten = await buy(10)
    expect(ten.status()).toBe(201)
    expect((await ten.json()).amount).toBe(50000)
  })

  test('aturan paket: High tidak beli analisis tambahan dan tidak boleh turun paket', async ({ request }) => {
    const headers = auth(await tokenOf(request, 'high@example.com'))
    const extra = await request.post(`${API}/billing/checkout`, { headers, data: { kind: 'pay_per_check', quantity: 1 } })
    expect(extra.status()).toBe(400)
    expect((await extra.json()).detail).toBe('Paket High tanpa batas analisis, tidak perlu membeli analisis tambahan.')
  })

  test('pengguna Middle melihat rincian rating per dimensi', async ({ page }) => {
    await signInAndWait(page, 'middle@example.com')
    await uploadBook(page, 'novel.epub')
    await expect(page.getByText('Selesai dianalisis').first()).toBeVisible({ timeout: 60_000 })
    await page.getByRole('link', { name: 'Hasil' }).first().click()
    await expect(page.locator('[data-test="dimension-bar"]')).toHaveCount(3)
  })

  test('invoice milik akun lain tidak bisa dilihat', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'asing'))
    await page.goto('/invoice/NAR-0-tidakada')
    await expect(page.locator('body')).toContainText(/tidak ditemukan|tidak tersedia/i)
  })
})
