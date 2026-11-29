import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PasswordField from '@/components/PasswordField.vue'

function open(props = {}) {
  return mount(PasswordField, { props: { id: 'sandi-baru', label: 'Kata sandi baru', modelValue: '', ...props }, global: { stubs: { Icon: { props: ['icon'], template: '<i :data-icon="icon" />' } } } })
}

describe('PasswordField', () => {
  it('menampilkan label yang terhubung ke kolomnya dan isi tersembunyi', () => {
    const w = open()
    expect(w.find('label').attributes('for')).toBe('sandi-baru')
    expect(w.find('input').attributes('id')).toBe('sandi-baru')
    expect(w.find('input').attributes('type')).toBe('password')
  })

  it('tombol mata menampilkan dan menyembunyikan isi kolom', async () => {
    const w = open()
    const toggle = w.find('[data-test="toggle-visibility"]')
    expect(toggle.attributes('aria-label')).toBe('Tampilkan kata sandi')
    expect(toggle.attributes('aria-pressed')).toBe('false')
    expect(toggle.find('i').attributes('data-icon')).toBe('lucide:eye')
    await toggle.trigger('click')
    expect(w.find('input').attributes('type')).toBe('text')
    expect(toggle.attributes('aria-label')).toBe('Sembunyikan kata sandi')
    expect(toggle.attributes('aria-pressed')).toBe('true')
    expect(toggle.find('i').attributes('data-icon')).toBe('lucide:eye-off')
    await toggle.trigger('click')
    expect(w.find('input').attributes('type')).toBe('password')
  })

  it('tombol mata tidak mengirim formulir', () => {
    expect(open().find('[data-test="toggle-visibility"]').attributes('type')).toBe('button')
  })

  it('mengetik memperbarui nilai dan memberi tahu bahwa kolom diubah', async () => {
    const w = open()
    await w.find('input').setValue('rahasia123')
    expect(w.emitted('update:modelValue')).toEqual([['rahasia123']])
    expect(w.emitted('edit')).toHaveLength(1)
  })

  it('nilai dari luar tampil di kolom', () => {
    expect(open({ modelValue: 'abc' }).find('input').element.value).toBe('abc')
  })

  it('pesan kesalahan tampil di bawah kolom dan ditandai untuk pembaca layar', () => {
    const w = open({ error: 'Kata sandi baru wajib diisi.' })
    expect(w.find('[data-test="error-sandi-baru"]').text()).toBe('Kata sandi baru wajib diisi.')
    expect(w.find('input').attributes('aria-invalid')).toBe('true')
    expect(w.find('input').attributes('aria-describedby')).toBe('error-sandi-baru')
  })

  it('tanpa kesalahan tidak ada pesan dan tanda salah', () => {
    const w = open()
    expect(w.find('[data-test="error-sandi-baru"]').exists()).toBe(false)
    expect(w.find('input').attributes('aria-invalid')).toBe('false')
    expect(w.find('input').attributes('aria-describedby')).toBeUndefined()
  })

  it('memakai petunjuk isian otomatis dan batas 72 karakter', () => {
    const w = open({ autocomplete: 'new-password', placeholder: 'Minimal 8 karakter' })
    expect(w.find('input').attributes('autocomplete')).toBe('new-password')
    expect(w.find('input').attributes('placeholder')).toBe('Minimal 8 karakter')
    expect(w.find('input').attributes('maxlength')).toBe('72')
  })

  it('tombol mata tidak memakai latar dan memakai gaya ikon', () => {
    const classes = open().find('[data-test="toggle-visibility"]').classes()
    expect(classes).toContain('icon-btn')
    expect(classes.some((c) => c.startsWith('bg-'))).toBe(false)
  })
})
