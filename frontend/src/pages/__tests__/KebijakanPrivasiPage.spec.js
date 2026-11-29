import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import KebijakanPrivasiPage from '@/pages/KebijakanPrivasiPage.vue'

const open = () => mount(KebijakanPrivasiPage)

describe('halaman kebijakan privasi', () => {
  it('punya judul dan tanggal pembaruan', () => {
    const w = open()
    expect(w.find('h1').text()).toBe('Kebijakan privasi')
    expect(w.text()).toContain('Diperbarui 26 November 2026')
  })

  it('memuat lima bagian dengan judul yang jelas', () => {
    const titles = open().findAll('[data-test="policy-section"] h2').map((h) => h.text())
    expect(titles).toEqual([
      'Data yang kami simpan',
      'Pemrosesan oleh pihak ketiga',
      'Apa yang bisa dilihat pengelola (admin)',
      'Penghapusan',
      'Email yang kami kirim',
    ])
  })

  it('daftar isi menaut ke setiap bagian', () => {
    const w = open()
    const links = w.findAll('nav a').map((a) => a.attributes('href'))
    const ids = w.findAll('[data-test="policy-section"]').map((s) => `#${s.attributes('id')}`)
    expect(links).toEqual(ids)
  })

  it('menyebut hal yang benar-benar dilakukan sistem', () => {
    const text = open().text()
    for (const fragment of [
      'Berkas aslinya tidak disimpan',
      'penyedia layanan AI',
      'Midtrans',
      'alamat email yang persis',
      'alasan tertulis',
      'tercatat dalam log',
      'bukti transaksi',
      'hangus',
      'tidak bisa dipulihkan',
      'Kami tidak mengirim email promosi',
      'pengingat saat paket berbayarmu hampir berakhir',
    ]) {
      expect(text, fragment).toContain(fragment)
    }
  })

  it('tidak mengarang alamat kontak atau klaim hukum', () => {
    const text = open().text()
    expect(text).not.toMatch(/@\w/)
    expect(text).not.toMatch(/GDPR|Undang-Undang|UU PDP|telepon|WhatsApp/i)
    expect(text).toContain('bukan nasihat hukum')
  })

  it('tidak memakai istilah teknis pembacaan dokumen di antarmuka', () => {
    expect(open().text()).not.toMatch(/OCR|scan|gambar/i)
  })

  it('menegaskan bahwa hasil adalah prediksi', () => {
    expect(open().text()).toContain('prediksi model')
  })
})
