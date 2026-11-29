import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ContactButton from '@/components/ContactButton.vue'
import { chatText, contactName, contactNumber, normalizeNumber, stampPage, whatsappLink } from '@/lib/contact'

describe('normalizeNumber', () => {
  it.each([
    ['08998361384', '628998361384'],
    ['+62 899-8361-384', '628998361384'],
    ['628998361384', '628998361384'],
    ['8998361384', '628998361384'],
    ['', ''],
    [null, ''],
    ['abc', ''],
  ])('%s menjadi %s', (raw, expected) => {
    expect(normalizeNumber(raw)).toBe(expected)
  })
})

describe('kontak bawaan', () => {
  it('memakai nomor pemilik dalam format internasional', () => {
    expect(contactNumber()).toBe('628998361384')
  })

  it('punya nama kontak', () => {
    expect(contactName()).toContain('Rana')
  })

  it('tautan memuat nomor dan teks awal yang aman untuk alamat', () => {
    const link = whatsappLink('kendala pembayaran pesanan NAR-1')
    expect(link.startsWith('https://wa.me/628998361384?text=')).toBe(true)
    expect(decodeURIComponent(link.split('text=')[1])).toContain('Kendala: kendala pembayaran pesanan NAR-1')
  })

  it('tanpa topik memakai sapaan umum', () => {
    expect(decodeURIComponent(whatsappLink().split('text=')[1])).toContain('Kendala: (tuliskan kendalamu di sini)')
  })
})

describe('ContactButton', () => {
  const open = (props = {}) => mount(ContactButton, { props, global: { stubs: { Icon: true } } })

  it('menampilkan label bawaan dan tautan WhatsApp', () => {
    const w = open()
    expect(w.text()).toBe('Hubungi via WhatsApp')
    expect(w.attributes('href')).toContain('wa.me/628998361384')
  })

  it('memakai label dan topik yang diberikan', () => {
    const w = open({ label: 'Hubungi admin', topic: 'uji' })
    expect(w.text()).toBe('Hubungi admin')
    expect(decodeURIComponent(w.attributes('href'))).toContain('uji')
  })

  it('nada terang tidak memakai gaya tombol', () => {
    expect(open({ tone: 'light' }).classes()).not.toContain('btn')
    expect(open().classes()).toContain('btn')
  })
})

describe('templat pesan WhatsApp', () => {
  it('berisi sapaan, halaman, kendala, dan terima kasih pada baris terpisah', () => {
    expect(chatText('masuk gagal', '/koleksi').split('\n')).toEqual([
      'Halo, saya pengguna NARAtive dan butuh bantuan.',
      '',
      'Halaman: /koleksi',
      'Kendala: masuk gagal',
      '',
      'Terima kasih.',
    ])
  })

  it('tanpa halaman baris Halaman tidak ada', () => {
    expect(chatText('masuk gagal')).not.toContain('Halaman:')
  })

  it('tanpa topik mengajak pengguna menuliskan kendalanya', () => {
    expect(chatText()).toContain('Kendala: (tuliskan kendalamu di sini)')
  })

  it('tautan memuat halaman dan baris baru yang disandikan untuk alamat', () => {
    const link = whatsappLink('uji', '/buku/3?a=1&b=2')
    expect(link).toContain('%0A')
    expect(decodeURIComponent(link.split('text=')[1])).toContain('Halaman: /buku/3?a=1&b=2')
  })

  it('stampPage memasang halaman yang sedang dibuka ke tautan saat diklik', () => {
    window.history.pushState({}, '', '/koleksi')
    const anchor = document.createElement('a')
    stampPage({ currentTarget: anchor }, 'kendala unggah')
    const text = decodeURIComponent(anchor.href.split('text=')[1])
    expect(text).toContain('Halaman: /koleksi')
    expect(text).toContain('Kendala: kendala unggah')
  })

  it('tombol kontak awalnya tanpa baris halaman dan memasangnya saat diklik', async () => {
    const w = mount(ContactButton, { global: { stubs: { Icon: true } } })
    expect(decodeURIComponent(w.attributes('href').split('text=')[1])).not.toContain('Halaman:')
    window.history.pushState({}, '', '/profil')
    await w.trigger('click')
    expect(decodeURIComponent(w.attributes('href').split('text=')[1])).toContain('Halaman: /profil')
  })
})

