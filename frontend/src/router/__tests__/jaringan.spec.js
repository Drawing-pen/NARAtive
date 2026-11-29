import { beforeEach, describe, expect, it } from 'vitest'
import router from '@/router'
import { PAGE_FAILED_MESSAGE, network } from '@/lib/network'

beforeEach(() => {
  network.notice = ''
  for (const name of ['boom', 'oke', 'lain']) if (router.hasRoute(name)) router.removeRoute(name)
})

describe('galat memuat halaman saat koneksi terputus', () => {
  it('potongan halaman yang gagal diunduh menampilkan pemberitahuan dan tetap di halaman semula', async () => {
    router.addRoute({ path: '/boom', name: 'boom', component: () => Promise.reject(new Error('Failed to fetch dynamically imported module: x.js')) })
    router.addRoute({ path: '/oke', name: 'oke', component: { template: '<div />' } })
    await router.push('/oke')
    await router.push('/boom').catch(() => {})
    expect(network.notice).toBe(PAGE_FAILED_MESSAGE)
    expect(router.currentRoute.value.path).toBe('/oke')
  })

  it('galat lain tidak menampilkan pemberitahuan koneksi', async () => {
    router.addRoute({ path: '/lain', name: 'lain', component: () => Promise.reject(new Error('Sesuatu yang lain')) })
    await router.push('/lain').catch(() => {})
    expect(network.notice).toBe('')
  })

  it('berhasil berpindah halaman menghapus pemberitahuan lama', async () => {
    router.addRoute({ path: '/oke', name: 'oke', component: { template: '<div />' } })
    network.notice = PAGE_FAILED_MESSAGE
    await router.push('/oke')
    expect(network.notice).toBe('')
  })
})
