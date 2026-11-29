import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import SeriesDialog from '@/components/SeriesDialog.vue'

const DOCS = [
  { id: 1, title: 'Bumi' },
  { id: 2, title: 'Bulan' },
  { id: 3, title: 'Matahari' },
  { id: 4, title: 'Bintang' },
]

function open(props = {}) {
  return mount(SeriesDialog, { props: { docs: DOCS, ...props }, global: { stubs: { Icon: true } } })
}

const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))
const byLabel = (w, label) => w.find(`[aria-label="${label}"]`)
const order = (w) => w.findAll('ol li span.truncate').map((s) => s.text())
const name = (w) => w.find('input[type="text"]')

describe('membuat seri baru', () => {
  it('berjudul Buat seri buku dan tanpa tombol bubarkan', () => {
    const w = open()
    expect(w.text()).toContain('Buat seri buku')
    expect(button(w, 'Bubarkan seri')).toBeUndefined()
  })

  it('menjelaskan bahwa tiap buku tetap dianalisis sendiri', () => {
    expect(open().text()).toContain('Tiap buku tetap dianalisis sendiri.')
  })

  it('mulai tanpa buku dan menawarkan semua buku untuk ditambahkan', () => {
    const w = open()
    expect(w.text()).toContain('Belum ada buku dipilih')
    expect(w.text()).toContain('0 buku, minimal 2')
    for (const d of DOCS) expect(byLabel(w, `Tambahkan ${d.title}`).exists()).toBe(true)
  })

  it('tombol simpan tidak terkunci dan menjelaskan apa yang kurang saat ditekan', async () => {
    const w = open()
    expect(button(w, 'Simpan seri').attributes('disabled')).toBeUndefined()
    await button(w, 'Simpan seri').trigger('click')
    expect(w.emitted('save')).toBeUndefined()
    expect(w.find('[data-test="error-nama-seri"]').text()).toBe('Nama seri wajib diisi.')
    expect(w.find('[data-test="error-urutan-baca"]').text()).toBe('Pilih minimal 2 buku untuk dijadikan seri.')
  })

  it('hanya nama yang kurang: hanya kolom nama diberi pesan', async () => {
    const w = open({ preselected: [1, 2] })
    await button(w, 'Simpan seri').trigger('click')
    expect(w.find('[data-test="error-nama-seri"]').exists()).toBe(true)
    expect(w.find('[data-test="error-urutan-baca"]').exists()).toBe(false)
  })

  it('hanya buku yang kurang: satu buku saja belum cukup', async () => {
    const w = open({ preselected: [1] })
    await name(w).setValue('Trilogi Bumi')
    await button(w, 'Simpan seri').trigger('click')
    expect(w.find('[data-test="error-nama-seri"]').exists()).toBe(false)
    expect(w.find('[data-test="error-urutan-baca"]').text()).toBe('Pilih minimal 2 buku untuk dijadikan seri.')
    expect(w.emitted('save')).toBeUndefined()
  })

  it('kolom ditandai untuk pembaca layar dan pesan hilang saat diperbaiki', async () => {
    const w = open()
    await button(w, 'Simpan seri').trigger('click')
    expect(name(w).attributes('aria-invalid')).toBe('true')
    expect(name(w).attributes('aria-describedby')).toBe('error-nama-seri')
    await name(w).setValue('Trilogi Bumi')
    expect(w.find('[data-test="error-nama-seri"]').exists()).toBe(false)
    await byLabel(w, 'Tambahkan Bumi').trigger('click')
    expect(w.find('[data-test="error-urutan-baca"]').exists()).toBe(false)
  })

  it('nama yang hanya spasi tidak cukup', async () => {
    const w = open({ preselected: [1, 2] })
    await name(w).setValue('    ')
    await button(w, 'Simpan seri').trigger('click')
    expect(w.find('[data-test="error-nama-seri"]').exists()).toBe(true)
    expect(w.emitted('save')).toBeUndefined()
  })

  it('tidak mengirim lagi saat sedang menyimpan', async () => {
    const w = open({ preselected: [1, 2], saving: true })
    await name(w).setValue('Seri')
    await name(w).trigger('keydown.enter')
    expect(w.emitted('save')).toBeUndefined()
  })

  it('buku yang sudah dipilih hilang dari daftar tambahan', async () => {
    const w = open()
    await byLabel(w, 'Tambahkan Bumi').trigger('click')
    expect(byLabel(w, 'Tambahkan Bumi').exists()).toBe(false)
    expect(order(w)).toEqual(['Bumi'])
  })

  it('mengirim nama yang dirapikan dan urutan id', async () => {
    const w = open()
    await name(w).setValue('  Trilogi Bumi  ')
    await byLabel(w, 'Tambahkan Bulan').trigger('click')
    await byLabel(w, 'Tambahkan Bumi').trigger('click')
    await button(w, 'Simpan seri').trigger('click')
    expect(w.emitted('save')).toEqual([[{ name: 'Trilogi Bumi', ids: [2, 1] }]])
  })

  it('tekan Enter di kolom nama juga menyimpan bila sudah sah', async () => {
    const w = open({ preselected: [1, 2] })
    await name(w).setValue('Seri Uji')
    await name(w).trigger('keydown.enter')
    expect(w.emitted('save')).toHaveLength(1)
  })

  it('Enter tidak menyimpan bila belum sah', async () => {
    const w = open({ preselected: [1] })
    await name(w).setValue('Seri Uji')
    await name(w).trigger('keydown.enter')
    expect(w.emitted('save')).toBeUndefined()
  })

  it('memakai pilihan awal sebagai urutan pertama', () => {
    expect(order(open({ preselected: [3, 1] }))).toEqual(['Matahari', 'Bumi'])
  })
})

describe('mengatur urutan', () => {
  const ready = () => open({ preselected: [1, 2, 3] })

  it('menaikkan dan menurunkan buku', async () => {
    const w = ready()
    await byLabel(w, 'Naikkan Bulan').trigger('click')
    expect(order(w)).toEqual(['Bulan', 'Bumi', 'Matahari'])
    await byLabel(w, 'Turunkan Bulan').trigger('click')
    expect(order(w)).toEqual(['Bumi', 'Bulan', 'Matahari'])
  })

  it('buku pertama tidak bisa dinaikkan dan yang terakhir tidak bisa diturunkan', () => {
    const w = ready()
    expect(byLabel(w, 'Naikkan Bumi').attributes('disabled')).toBeDefined()
    expect(byLabel(w, 'Turunkan Matahari').attributes('disabled')).toBeDefined()
    expect(byLabel(w, 'Naikkan Bulan').attributes('disabled')).toBeUndefined()
  })

  it('nomor urut mengikuti posisi', () => {
    expect(ready().findAll('ol li span.rounded-full').map((s) => s.text())).toEqual(['1', '2', '3'])
  })

  it('mengeluarkan buku mengembalikannya ke daftar tambahan', async () => {
    const w = ready()
    await byLabel(w, 'Keluarkan Bulan dari seri').trigger('click')
    expect(order(w)).toEqual(['Bumi', 'Matahari'])
    expect(byLabel(w, 'Tambahkan Bulan').exists()).toBe(true)
  })

  it('urutan baru ikut terkirim', async () => {
    const w = ready()
    await name(w).setValue('Seri')
    await byLabel(w, 'Turunkan Bumi').trigger('click')
    await button(w, 'Simpan seri').trigger('click')
    expect(w.emitted('save')[0][0].ids).toEqual([2, 1, 3])
  })

  it('daftar tambahan hilang bila semua buku sudah dipilih', () => {
    const w = open({ preselected: [1, 2, 3, 4] })
    expect(w.text()).not.toContain('Tambahkan buku')
  })
})

describe('mengubah seri yang ada', () => {
  const series = { id: 9, name: 'Trilogi Bumi', document_ids: [2, 1] }

  it('mengisi nama dan urutan dari seri', () => {
    const w = open({ series })
    expect(w.text()).toContain('Ubah seri')
    expect(name(w).element.value).toBe('Trilogi Bumi')
    expect(order(w)).toEqual(['Bulan', 'Bumi'])
  })

  it('seri menang atas pilihan awal', () => {
    expect(order(open({ series, preselected: [3, 4] }))).toEqual(['Bulan', 'Bumi'])
  })

  it('menawarkan membubarkan seri', async () => {
    const w = open({ series })
    await button(w, 'Bubarkan seri').trigger('click')
    expect(w.emitted('dissolve')).toHaveLength(1)
  })

  it('buku dari seri lain diberi catatan akan dipindah', () => {
    const w = open({ series, collections: [series, { id: 10, name: 'Seri Lain', document_ids: [3] }] })
    expect(w.text()).toContain('Akan dipindah dari seri "Seri Lain"')
    expect(w.text()).not.toContain('Akan dipindah dari seri "Trilogi Bumi"')
  })

  it('buku yang dikeluarkan dari seri ini sendiri tidak diberi catatan pindah', async () => {
    const w = open({ series, collections: [series] })
    await byLabel(w, 'Keluarkan Bulan dari seri').trigger('click')
    expect(byLabel(w, 'Tambahkan Bulan').exists()).toBe(true)
    expect(w.text()).not.toContain('Akan dipindah')
  })

  it('buku lepas tidak diberi catatan', () => {
    expect(open({ series, collections: [series] }).text()).not.toContain('Akan dipindah')
  })
})

describe('menyimpan dan menutup', () => {
  it('Batal menutup dialog', async () => {
    const w = open()
    await button(w, 'Batal').trigger('click')
    expect(w.emitted('close')).toHaveLength(1)
  })

  it('klik di luar kartu menutup dialog', async () => {
    const w = open()
    await w.find('.fixed').trigger('click')
    expect(w.emitted('close')).toHaveLength(1)
  })

  it('saat menyimpan, tombol terkunci dan tidak bisa ditutup', async () => {
    const w = open({ preselected: [1, 2], saving: true })
    await name(w).setValue('Seri')
    expect(button(w, 'Menyimpan…')).toBeTruthy()
    expect(button(w, 'Menyimpan…').attributes('disabled')).toBeDefined()
    expect(button(w, 'Batal').attributes('disabled')).toBeDefined()
    await w.find('.fixed').trigger('click')
    expect(w.emitted('close')).toBeUndefined()
  })

  it('menampilkan galat dari server', () => {
    const w = open({ error: 'Nama seri sudah dipakai.' })
    expect(w.find('[role="alert"]').text()).toBe('Nama seri sudah dipakai.')
  })

  it('tanpa galat tidak ada peringatan', () => {
    expect(open().find('[role="alert"]').exists()).toBe(false)
  })

  it('kolom nama dibatasi 150 karakter', () => {
    expect(name(open()).attributes('maxlength')).toBe('150')
  })
})

describe('buku acuan', () => {
  it('buku pertama diberi lencana Buku acuan dan buku lain bisa dijadikan acuan', async () => {
    const w = open({ preselected: [1, 2, 3] })
    expect(w.findAll('[data-test="anchor-badge"]')).toHaveLength(1)
    expect(w.find('ol li:first-child [data-test="anchor-badge"]').exists()).toBe(true)
    expect(w.findAll('[data-test="make-anchor"]')).toHaveLength(2)
    expect(w.find('[data-test="anchor-hint"]').text()).toContain('Buku pertama menjadi buku acuan')
  })

  it('Jadikan acuan memindahkan buku itu ke urutan pertama tanpa mengubah urutan lainnya', async () => {
    const w = open({ preselected: [1, 2, 3] })
    await byLabel(w, 'Jadikan Matahari buku acuan').trigger('click')
    expect(order(w)).toEqual(['Matahari', 'Bumi', 'Bulan'])
  })

  it('tanpa buku, petunjuk acuan tidak tampil', () => {
    expect(open().find('[data-test="anchor-hint"]').exists()).toBe(false)
  })

  it('urutan acuan ikut terkirim saat disimpan', async () => {
    const w = open({ preselected: [1, 2, 3] })
    await name(w).setValue('Seri')
    await byLabel(w, 'Jadikan Bulan buku acuan').trigger('click')
    await button(w, 'Simpan seri').trigger('click')
    expect(w.emitted('save')[0][0].ids).toEqual([2, 1, 3])
  })
})

describe('peringatan buku tidak nyambung', () => {
  const FLAGS = [{ id: 3, title: 'Matahari', reason: 'Ceritanya tentang resep kue, bukan petualangan.' }]

  it('tanpa penanda tidak ada peringatan', () => {
    expect(open({ preselected: [1, 2] }).find('[data-test="flags"]').exists()).toBe(false)
  })

  it('menampilkan judul dan alasan tiap buku yang ditandai', () => {
    const w = open({ preselected: [1, 2, 3], flags: FLAGS })
    expect(w.find('[data-test="flags"]').text()).toContain('tidak nyambung dengan buku acuan')
    expect(w.find('[data-test="flag"]').text()).toBe('Matahari: Ceritanya tentang resep kue, bukan petualangan.')
  })

  it('Tetap simpan mengirim seri apa adanya dengan penanda force', async () => {
    const w = open({ preselected: [1, 2, 3], flags: FLAGS })
    await name(w).setValue('Seri')
    await w.find('[data-test="force-save"]').trigger('click')
    expect(w.emitted('save')).toEqual([[{ name: 'Seri', ids: [1, 2, 3], force: true }]])
  })

  it('Keluarkan buku itu membuang buku yang ditandai dan meminta peringatan dibersihkan', async () => {
    const w = open({ preselected: [1, 2, 3], flags: FLAGS })
    await w.find('[data-test="drop-flagged"]').trigger('click')
    expect(order(w)).toEqual(['Bumi', 'Bulan'])
    expect(w.emitted('clear-flags')).toBeTruthy()
  })

  it('mengubah urutan atau isi seri membersihkan peringatan', async () => {
    const w = open({ preselected: [1, 2, 3], flags: FLAGS })
    await byLabel(w, 'Naikkan Bulan').trigger('click')
    expect(w.emitted('clear-flags')).toBeTruthy()
  })

  it('tombol di panel terkunci saat menyimpan', () => {
    const w = open({ preselected: [1, 2, 3], flags: FLAGS, saving: true })
    expect(w.find('[data-test="force-save"]').attributes('disabled')).toBeDefined()
    expect(w.find('[data-test="drop-flagged"]').attributes('disabled')).toBeDefined()
  })
})

describe('peringatan memindahkan buku dari seri lain', () => {
  const OTHER = { id: 10, name: 'Seri Lama', document_ids: [3, 4] }
  const withMove = (extra = {}) => open({ preselected: [1, 3], collections: [OTHER], ...extra })
  const fill = async (w) => {
    await name(w).setValue('Seri Baru')
    await button(w, 'Simpan seri').trigger('click')
  }

  it('menyimpan buku yang masih tergabung di seri lain menampilkan peringatan dan belum menyimpan', async () => {
    const w = withMove()
    await fill(w)
    expect(w.find('[data-test="moves"]').exists()).toBe(true)
    expect(w.find('[data-test="moves"]').text()).toContain('Buku berikut akan dipindah dari seri lain')
    expect(w.find('[data-test="move-item"]').text()).toBe('Matahari dari seri "Seri Lama"')
    expect(w.emitted('save')).toBeUndefined()
  })

  it('semua buku yang dipindah disebut beserta seri asalnya', async () => {
    const w = withMove({ preselected: [3, 4, 1], collections: [OTHER, { id: 11, name: 'Seri Satu Lagi', document_ids: [1] }] })
    await fill(w)
    expect(w.findAll('[data-test="move-item"]').map((li) => li.text())).toEqual([
      'Matahari dari seri "Seri Lama"',
      'Bintang dari seri "Seri Lama"',
      'Bumi dari seri "Seri Satu Lagi"',
    ])
  })

  it('Ya, pindahkan melanjutkan penyimpanan', async () => {
    const w = withMove()
    await fill(w)
    await w.find('[data-test="confirm-move"]').trigger('click')
    expect(w.emitted('save')).toEqual([[{ name: 'Seri Baru', ids: [1, 3] }]])
    expect(w.find('[data-test="moves"]').exists()).toBe(false)
  })

  it('Kembali menutup peringatan tanpa menyimpan dan buku tetap terpilih', async () => {
    const w = withMove()
    await fill(w)
    await w.find('[data-test="cancel-move"]').trigger('click')
    expect(w.find('[data-test="moves"]').exists()).toBe(false)
    expect(w.emitted('save')).toBeUndefined()
    expect(order(w)).toEqual(['Bumi', 'Matahari'])
  })

  it('tanpa buku yang berasal dari seri lain tidak ada peringatan', async () => {
    const w = open({ preselected: [1, 2], collections: [OTHER] })
    await fill(w)
    expect(w.find('[data-test="moves"]').exists()).toBe(false)
    expect(w.emitted('save')).toHaveLength(1)
  })

  it('buku yang sudah anggota seri yang sedang diubah bukan dianggap pindahan', async () => {
    const series = { id: 10, name: 'Seri Lama', document_ids: [3, 4] }
    const w = open({ series, collections: [series] })
    await button(w, 'Simpan seri').trigger('click')
    expect(w.find('[data-test="moves"]').exists()).toBe(false)
    expect(w.emitted('save')).toHaveLength(1)
  })

  it('mengubah isi seri setelah peringatan membatalkan persetujuan sebelumnya', async () => {
    const w = withMove()
    await fill(w)
    await w.find('[data-test="confirm-move"]').trigger('click')
    await byLabel(w, 'Tambahkan Bulan').trigger('click')
    await button(w, 'Simpan seri').trigger('click')
    expect(w.find('[data-test="moves"]').exists()).toBe(true)
    expect(w.emitted('save')).toHaveLength(1)
  })

  it('tombol di peringatan terkunci saat menyimpan', async () => {
    const w = withMove()
    await fill(w)
    await w.setProps({ saving: true })
    expect(w.find('[data-test="confirm-move"]').attributes('disabled')).toBeDefined()
    expect(w.find('[data-test="cancel-move"]').attributes('disabled')).toBeDefined()
  })

  it('kesalahan kolom tetap diperiksa lebih dulu sebelum peringatan pindah', async () => {
    const w = withMove()
    await button(w, 'Simpan seri').trigger('click')
    expect(w.find('[data-test="error-nama-seri"]').exists()).toBe(true)
    expect(w.find('[data-test="moves"]').exists()).toBe(false)
  })

  it('tombol ikon pada daftar urutan tidak memakai latar', () => {
    const w = open({ preselected: [1, 2] })
    for (const label of ['Naikkan Bumi', 'Turunkan Bumi', 'Keluarkan Bumi dari seri']) {
      const classes = byLabel(w, label).classes()
      expect(classes, label).toContain('icon-btn')
      expect(classes.some((c) => c.startsWith('bg-')), label).toBe(false)
    }
  })
})
