import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import NotFoundPage from '@/pages/NotFoundPage.vue'

function open() {
  return mount(NotFoundPage, { global: { stubs: { Icon: true, RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } } } })
}

describe('halaman tidak ditemukan', () => {
  it('menyatakan halamannya tidak ditemukan', () => {
    expect(open().find('h1').text()).toBe('Halaman tidak ditemukan')
  })

  it('tombolnya bertuliskan Ke Koleksi dan menuju halaman koleksi', () => {
    const link = open().find('a')
    expect(link.text()).toBe('Ke Koleksi')
    expect(JSON.parse(link.attributes('data-to'))).toEqual({ name: 'library' })
  })

  it('tidak menawarkan tombol ke beranda', () => {
    expect(open().text()).not.toContain('Beranda')
  })
})
