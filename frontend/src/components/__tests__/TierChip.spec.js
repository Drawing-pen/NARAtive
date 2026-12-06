import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import TierChip from '@/components/TierChip.vue'

const chip = (props) => mount(TierChip, { props, global: { stubs: { Icon: { props: ['icon'], template: '<i :data-icon="icon" />' } } } })

describe('lencana paket', () => {
  it('terkunci: memakai ikon gembok tertutup', () => {
    expect(chip({ tier: 'middle' }).find('i').attributes('data-icon')).toBe('lucide:lock')
    expect(chip({ tier: 'high', open: false }).find('i').attributes('data-icon')).toBe('lucide:lock')
  })

  it('paket sudah cukup: memakai gembok terbuka', () => {
    expect(chip({ tier: 'middle', open: true }).find('i').attributes('data-icon')).toBe('lucide:lock-open')
    expect(chip({ tier: 'high', open: true }).find('i').attributes('data-icon')).toBe('lucide:lock-open')
  })

  it('Standard tetap memakai ikon pengguna', () => {
    expect(chip({ tier: 'standard', open: true }).find('i').attributes('data-icon')).toBe('lucide:user')
  })

  it('label tetap tampil', () => {
    expect(chip({ tier: 'high', open: true }).text()).toBe('High')
  })
})
