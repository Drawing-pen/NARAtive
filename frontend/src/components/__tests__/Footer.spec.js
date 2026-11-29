import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import Footer from '@/components/Footer.vue'

function open() {
  return mount(Footer, {
    global: { stubs: { Logo: true, Icon: true, RouterLink: { props: ['to'], template: '<a :data-to="to.name"><slot /></a>' } } },
  })
}

describe('footer', () => {
  it('memuat tautan beranda, koleksi, berlangganan, dan kebijakan privasi', () => {
    const links = open().findAll('nav a[data-to]').map((a) => [a.text(), a.attributes('data-to')])
    expect(links).toEqual([
      ['Beranda', 'home'],
      ['Koleksi', 'library'],
      ['Berlangganan', 'plans'],
      ['Kebijakan privasi', 'privacy'],
    ])
  })

  it('memuat tombol WhatsApp ke nomor kontak yang terbuka di tab baru', () => {
    const link = open().find('[data-test="contact"]')
    expect(link.attributes('href')).toMatch(/^https:\/\/wa\.me\/628998361384\?text=/)
    expect(link.attributes('target')).toBe('_blank')
    expect(link.attributes('rel')).toContain('noopener')
  })

  it('menyebut bahwa sistem dirancang untuk bahasa Indonesia dan Inggris', () => {
    expect(open().find('[data-test="language-note"]').text()).toBe('Dirancang untuk naskah berbahasa Indonesia dan Inggris.')
  })
})
