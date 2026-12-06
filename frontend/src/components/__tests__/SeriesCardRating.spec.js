import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import SeriesCard from '@/components/SeriesCard.vue'

const books = [
  { id: 1, title: 'A', page_count: 10, status: 'done' },
  { id: 2, title: 'B', page_count: 12, status: 'done' },
]
const card = (extra = {}) => mount(SeriesCard, { props: { group: { id: 5, name: 'Seri Naga', books, ...extra } }, global: { stubs: { Icon: true, RatingBadge: { props: ['rating'], template: '<span data-test="badge">{{ rating }}</span>' } } } })

describe('kartu seri: rating gabungan', () => {
  it('menampilkan lencana rating dan rentang usia bila ada', () => {
    const w = card({ rating: 'Mature', age_range: '17+' })
    expect(w.find('[data-test="badge"]').text()).toBe('Mature')
    expect(w.find('[data-test="series-age"]').text()).toBe('17+')
  })

  it('tidak menampilkan apa pun bila rating belum ada (paket bukan High atau bagian belum selesai)', () => {
    const w = card({ rating: null, age_range: null })
    expect(w.find('[data-test="series-rating"]').exists()).toBe(false)
  })

  it('tanpa bidang rating sama sekali kartu tetap tampil', () => {
    expect(card().find('[data-test="series-rating"]').exists()).toBe(false)
  })
})
