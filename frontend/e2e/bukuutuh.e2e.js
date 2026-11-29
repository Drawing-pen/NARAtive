import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { API, fixture, newUser, signInAndWait, tokenOf } from './utils.js'

const auth = (token) => ({ Authorization: `Bearer ${token}` })

async function seedSeries(request, email, name = 'Seri Uji Utuh') {
  const headers = auth(await tokenOf(request, email))
  const epub = readFileSync(fixture('novel.epub'))
  const ids = []
  for (let i = 0; i < 2; i += 1) {
    const sent = await request.post(`${API}/documents`, { headers, multipart: { file: { name: `${name} bagian ${i + 1}.epub`, mimeType: 'application/epub+zip', buffer: epub } } })
    expect(sent.status()).toBe(201)
    ids.push((await sent.json()).id)
  }
  const until = Date.now() + 90_000
  let statuses = []
  while (Date.now() < until) {
    statuses = await Promise.all(ids.map(async (id) => (await (await request.get(`${API}/documents/${id}`, { headers })).json()).status))
    if (statuses.every((status) => status === 'done')) break
    await new Promise((done) => setTimeout(done, 1000))
  }
  expect(statuses).toEqual(['done', 'done'])
  const created = await request.post(`${API}/collections`, { headers, data: { name, document_ids: ids } })
  expect(created.status()).toBe(201)
  return { headers, seriesId: (await created.json()).id, ids }
}

async function summariseParts(request, headers, ids) {
  for (const id of ids) {
    const started = await request.post(`${API}/documents/${id}/summary`, { headers })
    expect(started.status()).toBe(202)
  }
  const until = Date.now() + 90_000
  let statuses = []
  while (Date.now() < until) {
    statuses = await Promise.all(ids.map(async (id) => (await (await request.get(`${API}/documents/${id}/summary`, { headers })).json()).status))
    if (statuses.every((status) => status === 'done')) break
    await new Promise((done) => setTimeout(done, 1000))
  }
  expect(statuses).toEqual(['done', 'done'])
}

test.describe('Buku Utuh', () => {
  test('High: tombol di penampil seri membuka halaman dengan hasil gabungan', async ({ page, request }) => {
    const { seriesId } = await seedSeries(request, 'high@example.com')
    await signInAndWait(page, 'high@example.com')
    await page.getByText('Seri Uji Utuh').first().click()
    await page.getByRole('button', { name: 'Satukan jadi Buku Utuh' }).click()
    await expect(page).toHaveURL(new RegExp(`/seri/${seriesId}$`))
    await expect(page.getByRole('heading', { level: 1, name: 'Seri Uji Utuh' })).toBeVisible()
    await expect(page.locator('[data-test="age"]')).toHaveText('21+')
    await expect(page.locator('[data-test="part"]')).toHaveCount(2)
    for (const row of await page.locator('[data-test="part"]').all()) await expect(row).toContainText('Mature')
    await expect(page.locator('[data-test="dimension-bar"]')).toHaveCount(3)
    await expect(page.locator('body')).toContainText('berkas asli tidak digabung')
  })

  test('judul bagian menaut ke hasil bagian itu', async ({ page, request }) => {
    const { seriesId } = await seedSeries(request, 'high@example.com', 'Seri Tautan')
    await signInAndWait(page, 'high@example.com')
    await page.goto(`/seri/${seriesId}`)
    await page.locator('[data-test="part"] a').first().click()
    await expect(page).toHaveURL(/\/buku\/\d+$/)
  })

  test('Middle: halaman terkunci dan server menolak', async ({ page, request }) => {
    const { seriesId, headers } = await seedSeries(request, 'middle@example.com')
    await signInAndWait(page, 'middle@example.com')
    await page.goto(`/seri/${seriesId}`)
    await expect(page.locator('body')).toContainText('Buku Utuh khusus High Tier')
    const res = await request.get(`${API}/collections/${seriesId}/whole`, { headers })
    expect(res.status()).toBe(403)
    expect((await res.json()).detail).toBe('Fitur ini khusus pengguna High Tier.')
  })

  test('Standard: tombol di penampil seri memunculkan ajakan paket High', async ({ page, request }) => {
    const email = await newUser(request, 'seri')
    await seedSeries(request, email)
    await signInAndWait(page, email)
    await page.getByText('Seri Uji Utuh').first().click()
    await page.getByRole('button', { name: 'Satukan jadi Buku Utuh' }).click()
    await expect(page).toHaveURL(/\/koleksi$/)
    await expect(page.locator('body')).toContainText('Buku Utuh menggabungkan hasil analisis')
  })

  test('seri milik akun High lain tidak ditemukan', async ({ request }) => {
    const { seriesId } = await seedSeries(request, 'high@example.com', 'Seri Pribadi')
    const stranger = await newUser(request, 'lain')
    const headers = auth(await tokenOf(request, stranger))
    const order = await request.post(`${API}/billing/checkout`, { headers, data: { kind: 'upgrade', plan: 'high' } })
    expect(order.status()).toBe(201)
    const paid = await request.post(`${API}/billing/transactions/${(await order.json()).order_id}/simulate-pay`, { headers })
    expect(paid.ok()).toBe(true)
    const res = await request.get(`${API}/collections/${seriesId}/whole`, { headers })
    expect(res.status()).toBe(404)
    expect((await res.json()).detail).toBe('Koleksi tidak ditemukan.')
  })

  test('rangkuman tiap bagian dibuat otomatis sehingga rangkuman gabungan siap dibuat', async ({ page, request }) => {
    const { seriesId, headers } = await seedSeries(request, 'high@example.com', 'Seri Tanpa Rangkuman')
    await expect
      .poll(async () => (await (await request.get(`${API}/collections/${seriesId}/whole/summary`, { headers })).json()).ready, { timeout: 90_000 })
      .toBe(true)
    await signInAndWait(page, 'high@example.com')
    await page.goto(`/seri/${seriesId}/rangkuman`)
    await expect(page.locator('[data-test="missing-part"]')).toHaveCount(0)
    await expect(page.locator('[data-test="summary-create"]')).toBeEnabled()
  })

  test('rangkuman gabungan dibuat dari rangkuman tiap bagian', async ({ page, request }) => {
    const { seriesId, headers, ids } = await seedSeries(request, 'high@example.com', 'Seri Dengan Rangkuman')
    await summariseParts(request, headers, ids)
    await signInAndWait(page, 'high@example.com')
    await page.goto(`/seri/${seriesId}/rangkuman`)
    await expect(page.locator('[data-test="summary-missing"]')).toHaveCount(0)
    await page.getByRole('button', { name: 'Buat rangkuman gabungan' }).click()
    await expect(page.locator('[data-test="summary-text"]')).toHaveText('Rangkuman uji gabungan.', { timeout: 60_000 })
    await expect(page.getByRole('button', { name: 'Buat ulang' })).toBeVisible()
    const body = await (await request.get(`${API}/collections/${seriesId}/whole/summary`, { headers })).json()
    expect(body).toMatchObject({ status: 'done', overall: 'Rangkuman uji gabungan.', outdated: false, ready: true })
  })

  test('mengubah urutan seri membuat rangkuman gabungan usang', async ({ page, request }) => {
    const { seriesId, headers, ids } = await seedSeries(request, 'high@example.com', 'Seri Berubah')
    await summariseParts(request, headers, ids)
    await request.post(`${API}/collections/${seriesId}/whole/summary`, { headers })
    await expect.poll(async () => (await (await request.get(`${API}/collections/${seriesId}/whole/summary`, { headers })).json()).status, { timeout: 60_000 }).toBe('done')
    await request.put(`${API}/collections/${seriesId}`, { headers, data: { name: 'Seri Berubah', document_ids: [...ids].reverse() } })
    await signInAndWait(page, 'high@example.com')
    await page.goto(`/seri/${seriesId}/rangkuman`)
    await expect(page.locator('[data-test="summary-outdated"]')).toBeVisible()
  })

  test('halaman Buku Utuh punya sidebar untuk berpindah antar halaman seri', async ({ page, request }) => {
    const { seriesId } = await seedSeries(request, 'high@example.com', 'Seri Bersidebar')
    await signInAndWait(page, 'high@example.com')
    await page.goto(`/seri/${seriesId}`)
    const sidebar = page.locator('aside nav[aria-label="Menu buku"]')
    await expect(sidebar.getByRole('link', { name: 'Hasil analisis' })).toBeVisible()
    await expect(page.locator('aside [data-test="parts-nav"] a')).toHaveCount(2)
    await sidebar.getByRole('link', { name: 'Rangkuman' }).click()
    await expect(page).toHaveURL(new RegExp(`/seri/${seriesId}/rangkuman$`))
    await sidebar.getByRole('link', { name: 'Mode baca' }).click()
    await expect(page).toHaveURL(new RegExp(`/seri/${seriesId}/baca$`))
    await expect(page.locator('[data-test="part-marker"]')).toContainText('Bagian 1 dari 2')
    await page.locator('aside [data-test="parts-nav"] a').first().click()
    await expect(page).toHaveURL(/\/buku\/\d+$/)
  })
})
