import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h, nextTick } from 'vue'
import FieldError from '@/components/FieldError.vue'
import { describedBy, useFieldErrors } from '@/lib/validation'

describe('useFieldErrors', () => {
  it('set mengganti semua pesan dan melaporkan apakah semuanya valid', () => {
    const { errors, set, any } = useFieldErrors(['a', 'b'])
    expect(set({ a: 'salah' })).toBe(false)
    expect(errors.a).toBe('salah')
    expect(any()).toBe(true)
    expect(set({})).toBe(true)
    expect(errors.a).toBeUndefined()
    expect(any()).toBe(false)
  })

  it('clear dengan nama menghapus satu kolom saja', () => {
    const { errors, set, clear } = useFieldErrors()
    set({ a: '1', b: '2' })
    clear('a')
    expect(errors.a).toBeUndefined()
    expect(errors.b).toBe('2')
  })

  it('clear tanpa nama menghapus semuanya', () => {
    const { errors, set, clear } = useFieldErrors()
    set({ a: '1', b: '2' })
    clear()
    expect(Object.keys(errors)).toHaveLength(0)
  })

  describe('fokus', () => {
    beforeEach(() => {
      document.body.innerHTML = '<input id="a"><input id="b"><input id="c">'
    })

    it('memindahkan fokus ke kolom pertama yang bermasalah menurut urutan', async () => {
      const { set } = useFieldErrors(['a', 'b', 'c'])
      set({ c: 'x', b: 'y' })
      await nextTick()
      expect(document.activeElement.id).toBe('b')
    })

    it('tanpa urutan memakai kolom pertama yang ada', async () => {
      const { set } = useFieldErrors()
      set({ c: 'x' })
      await nextTick()
      expect(document.activeElement.id).toBe('c')
    })

    it('kolom yang tidak ada di halaman tidak menimbulkan galat', async () => {
      const { set } = useFieldErrors(['zzz'])
      expect(() => set({ zzz: 'x' })).not.toThrow()
      await nextTick()
    })
  })
})

describe('describedBy', () => {
  it('mengembalikan id pesan hanya bila ada galat', () => {
    expect(describedBy({ email: 'salah' }, 'email')).toBe('error-email')
    expect(describedBy({}, 'email')).toBeUndefined()
  })
})

describe('FieldError', () => {
  const open = (props) => mount(FieldError, { props, global: { stubs: { Icon: true } } })

  it('menampilkan pesan dengan id dan penanda uji sesuai kolom', () => {
    const w = open({ field: 'email', message: 'Email wajib diisi.' })
    expect(w.attributes('id')).toBe('error-email')
    expect(w.attributes('data-test')).toBe('error-email')
    expect(w.attributes('role')).toBe('alert')
    expect(w.text()).toBe('Email wajib diisi.')
  })

  it('tanpa pesan tidak menampilkan apa pun', () => {
    expect(open({ field: 'email', message: '' }).find('p').exists()).toBe(false)
  })

  it('bisa dipakai di dalam komponen lain dengan errors reaktif', async () => {
    const Host = defineComponent({
      setup() {
        const { errors, set } = useFieldErrors(['email'])
        return () => h('div', [h('button', { onClick: () => set({ email: 'kosong' }) }), h(FieldError, { field: 'email', message: errors.email })])
      },
    })
    const w = mount(Host, { global: { stubs: { Icon: true } } })
    expect(w.find('[data-test="error-email"]').exists()).toBe(false)
    await w.find('button').trigger('click')
    expect(w.find('[data-test="error-email"]').text()).toBe('kosong')
  })
})
