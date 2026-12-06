import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()

vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))
vi.mock('@/lib/auth', () => ({ hasTier: () => true }))

import BukuUtuhPage from '@/pages/BukuUtuhPage.vue'

const WHOLE = {
  id: 4, name: 'Seri: "Naga"/1', part_count: 2, page_count: 20, chapter_count: 2, paragraph_count: 4,
  rating: 'Mature', age_range: '17+', adult_percent: 50, heaviness: 10,
  dimensions: [], reasons: [], note: '', parts: [],
}

function serve(exportResult) {
  get.mockImplementation(async (url) => {
    if (url === '/collections/4/whole') return { data: WHOLE }
    if (url === '/collections/4/whole/export') {
      if (exportResult instanceof Error) throw exportResult
      return { data: new Blob(['%PDF']) }
    }
    throw new Error(`url tak terduga: ${url}`)
  })
}

async function open() {
  const w = mount(BukuUtuhPage, { props: { id: '4' }, global: { stubs: { Icon: true, RouterLink: true, RatingBadge: true, TierLock: true } } })
  await flushPromises()
  return w
}

let clicked
beforeEach(() => {
  get.mockReset()
  clicked = []
  URL.createObjectURL = vi.fn(() => 'blob:x')
  URL.revokeObjectURL = vi.fn()
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () { clicked.push(this.download) })
})

describe('unduh PDF Buku Utuh', () => {
  it('tombol unduh tampil dan tidak memanggil ekspor sebelum ditekan', async () => {
    serve()
    const w = await open()
    expect(w.find('[data-test="export"]').exists()).toBe(true)
    expect(get).not.toHaveBeenCalledWith('/collections/4/whole/export', expect.anything())
  })

  it('menekannya meminta berkas dan mengunduh dengan nama yang disaring', async () => {
    serve()
    const w = await open()
    await w.find('[data-test="export"]').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/collections/4/whole/export', { responseType: 'blob' })
    expect(clicked).toEqual(['NARAtive - Seri_ _Naga__1.pdf'])
  })

  it('kegagalan menampilkan pesan dari server tanpa mengunduh apa pun', async () => {
    serve(Object.assign(new Error('x'), { response: { status: 500, data: { detail: 'Gagal menyusun PDF. Coba lagi.' } } }))
    const w = await open()
    await w.find('[data-test="export"]').trigger('click')
    await flushPromises()
    expect(w.find('[data-test="export-error"]').text()).toBe('Gagal menyusun PDF. Coba lagi.')
    expect(clicked).toEqual([])
  })
})
