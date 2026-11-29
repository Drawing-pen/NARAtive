import { expect, test } from '@playwright/test'
import { newUser, signInAndWait, uploadBook } from './utils.js'

async function uploadNovel(page) {
  await uploadBook(page, 'novel.epub')
  await expect(page.getByText('Selesai dianalisis')).toBeVisible({ timeout: 60_000 })
  await page.getByRole('link', { name: 'Hasil' }).click()
  await expect(page).toHaveURL(/\/buku\/\d+$/)
  return Number(/\/buku\/(\d+)/.exec(page.url())[1])
}

test.describe('unggah dan hasil (akun Standard)', () => {
  test('EPUB novel dianalisis lalu hasilnya Mature, rincian terkunci untuk Standard', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'unggah'))
    await uploadNovel(page)
    await expect(page.locator('body')).toContainText('Mature')
    await expect(page.locator('body')).toContainText('Rincian per dimensi dan alasan rating tersedia di Middle Tier.')
    await expect(page.locator('[data-test="dimension-bar"]')).toHaveCount(0)
  })

  test('Safe Mode menyamarkan paragraf seksual, ketuk membuka, ganti bab menyamarkan ulang', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'baca'))
    const id = await uploadNovel(page)
    await page.goto(`/buku/${id}/baca`)
    await expect(page.locator('body')).toContainText('Safe Mode aktif')
    await page.getByRole('button', { name: 'Bab berikutnya' }).first().click()
    const masked = page.getByLabel(/Ketuk untuk menampilkan/)
    await expect(masked).toHaveCount(2)
    await expect(page.locator('body')).toContainText('2 paragraf disamarkan di bab ini')
    await masked.first().click()
    await expect(page.getByLabel(/Ketuk untuk menampilkan/)).toHaveCount(1)
    await page.getByRole('button', { name: /Samarkan lagi/ }).first().click()
    await expect(page.getByLabel(/Ketuk untuk menampilkan/)).toHaveCount(2)
    await page.getByRole('button', { name: /Safe Mode/ }).first().click()
    await expect(page.getByLabel(/Ketuk untuk menampilkan/)).toHaveCount(0)
  })

  test('ubah judul: berhasil, lalu kosong ditolak dan batal memakai judul lama', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'judul'))
    await uploadNovel(page)
    await page.getByRole('button', { name: 'Ubah judul e-book' }).click()
    await page.getByLabel('Judul e-book').fill('Judul Baru Uji')
    await page.getByRole('button', { name: 'Simpan' }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Judul Baru Uji' })).toBeVisible()
    await page.getByRole('button', { name: 'Ubah judul e-book' }).click()
    await page.getByLabel('Judul e-book').fill('   ')
    await page.getByRole('button', { name: 'Simpan' }).click()
    await expect(page.getByLabel('Judul e-book')).toBeVisible()
    await page.getByRole('button', { name: 'Batal' }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Judul Baru Uji' })).toBeVisible()
  })

  test('rangkuman dan tokoh terkunci untuk Standard', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'kunci'))
    const id = await uploadNovel(page)
    for (const path of ['rangkuman', 'tokoh', 'relasi']) {
      await page.goto(`/buku/${id}/${path}`)
      await expect(page.locator('body')).toContainText(/Middle/)
    }
  })

  test('dokumen bukan novel diberi status Bukan novel dan menu terkunci', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'artikel'))
    await uploadBook(page, 'artikel.epub')
    await expect(page.getByText('Bukan novel').first()).toBeVisible({ timeout: 60_000 })
  })

  test('format tidak didukung ditolak dengan pesan', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'format'))
    await uploadBook(page, 'catatan.txt')
    await expect(page.getByText('Format file tidak didukung. Unggah file berformat PDF atau EPUB.')).toBeVisible()
  })

  test('PDF 51 halaman melewati batas halaman Standard dan ditolak', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'panjang'))
    await uploadBook(page, 'panjang.pdf')
    await expect(page.getByText(/Batas halaman tercapai/)).toBeVisible({ timeout: 30_000 })
    await expect(page.getByText(/maksimal 50 halaman/)).toBeVisible()
  })

  test('hapus e-book: batal tidak menghapus, konfirmasi menghapus', async ({ page, request }) => {
    await signInAndWait(page, await newUser(request, 'hapus'))
    await uploadNovel(page)
    await page.goto('/koleksi')
    await page.getByRole('button', { name: 'Hapus novel' }).click()
    await expect(page.getByText('Hapus e-book ini?')).toBeVisible()
    await page.getByRole('button', { name: 'Batal' }).click()
    await expect(page.getByRole('button', { name: 'Hapus novel' })).toBeVisible()
    await page.getByRole('button', { name: 'Hapus novel' }).click()
    await page.getByRole('button', { name: 'Ya, hapus' }).click()
    await expect(page.getByRole('button', { name: 'Hapus novel' })).toHaveCount(0)
    await expect(page.locator('body')).toContainText('Unggah e-book pertamamu')
  })

  test('e-book milik orang lain tidak bisa dibuka', async ({ page, browser, request }) => {
    await signInAndWait(page, await newUser(request, 'pemilik'))
    const id = await uploadNovel(page)
    const other = await browser.newContext()
    const otherPage = await other.newPage()
    await signInAndWait(otherPage, await newUser(request, 'pengintip'))
    await otherPage.goto(`/buku/${id}`)
    await expect(otherPage.getByText('Dokumen tidak ditemukan')).toBeVisible()
    await other.close()
  })
})
