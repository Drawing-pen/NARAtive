import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
vi.mock('@/lib/api', () => ({
  default: { get: (...args) => get(...args) },
  errorMessage: (e, fallback) => e?.response?.data?.detail ?? fallback,
}))

import ReadingModePage from '@/pages/ReadingModePage.vue'

const STANDARD = { profanity: null, sexual: 0.5, violence: null }

function para(idx, chapter_no, text, scores = {}) {
  return { idx, chapter_no, text, profanity: 0, sexual: 0, violence: 0, emotion: 'happy', ...scores }
}

const CHAPTERS = [
  { number: 1, title: 'Bab Satu' },
  { number: 2, title: 'Bab Dua' },
]

const PARAGRAPHS = [
  para(0, 1, 'Pembuka yang aman.'),
  para(1, 1, 'Adegan intim di sini.', { sexual: 0.9 }),
  para(2, 1, 'Perkelahian di gang.', { violence: 0.95, profanity: 0.8 }),
  para(3, 2, 'Bab dua yang aman.'),
  para(4, 2, 'Adegan intim bab dua.', { sexual: 0.7 }),
]

function serve({ doc = { id: 1, title: 'Buku Uji', status: 'done' }, paragraphs = PARAGRAPHS, sensitivity = { thresholds: STANDARD } } = {}) {
  get.mockImplementation(async (url) => {
    if (url === '/documents/1') return { data: doc }
    if (url === '/documents/1/chapters') return { data: CHAPTERS }
    if (url === '/documents/1/paragraphs') return { data: paragraphs }
    if (url === '/sensitivity') {
      if (sensitivity instanceof Error) throw sensitivity
      return { data: sensitivity }
    }
    throw new Error(`url tak terduga: ${url}`)
  })
}

async function open() {
  const wrapper = mount(ReadingModePage, {
    props: { id: '1' },
    global: { stubs: { Icon: true, RouterLink: { template: '<a><slot /></a>' } } },
  })
  await flushPromises()
  return wrapper
}

const hiddenButtons = (w) => w.findAll('button.para')
const buttonByText = (w, text) => w.findAll('button').find((b) => b.text().includes(text))
const bodyText = (w) => w.find('article').text()

beforeEach(() => {
  get.mockReset()
  localStorage.clear()
  window.scrollTo = vi.fn()
})

describe('Safe Mode standar', () => {
  it('menyamarkan hanya paragraf seksual dan membiarkan sisanya terbaca', async () => {
    serve()
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(1)
    expect(hiddenButtons(w)[0].attributes('aria-label')).toBe('Paragraf seksual disamarkan. Ketuk untuk menampilkan.')
    expect(hiddenButtons(w)[0].text()).toContain('Adegan seksual disamarkan')
    expect(w.text()).toContain('Pembuka yang aman.')
    expect(w.text()).toContain('Perkelahian di gang.')
  })

  it('menyebut jumlah paragraf yang disamarkan di bab itu', async () => {
    serve()
    const w = await open()
    expect(w.find('header').text()).toContain('1 paragraf disamarkan di bab ini')
  })

  it('menyebut bahwa tidak ada paragraf yang disamarkan', async () => {
    serve({ paragraphs: [para(0, 1, 'Semua aman.'), para(1, 2, 'Aman juga.')] })
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(0)
    expect(w.find('header').text()).toContain('Safe Mode aktif · tidak ada paragraf disamarkan di bab ini')
  })

  it('menyamarkan paragraf yang skornya tepat sama dengan ambang', async () => {
    serve({ paragraphs: [para(0, 1, 'Tepat di ambang.', { sexual: 0.5 }), para(1, 1, 'Sedikit di bawah.', { sexual: 0.49 })] })
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(1)
    expect(w.text()).toContain('Sedikit di bawah.')
  })

  it('tidak menyamarkan paragraf yang belum punya skor', async () => {
    serve({ paragraphs: [para(0, 1, 'Belum dinilai.', { sexual: null, violence: null, profanity: null })] })
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(0)
  })

  it('hanya menghitung paragraf pada bab yang sedang dibaca', async () => {
    serve()
    const w = await open()
    expect(bodyText(w)).not.toContain('Bab dua yang aman.')
    expect(w.find('header').text()).toContain('1 paragraf disamarkan')
  })
})

describe('membuka dan menyamarkan kembali', () => {
  it('mengetuk paragraf membukanya dan menyediakan tombol samarkan lagi', async () => {
    serve()
    const w = await open()
    await hiddenButtons(w)[0].trigger('click')
    expect(hiddenButtons(w)).toHaveLength(0)
    expect(w.text()).toContain('Adegan intim di sini.')
    expect(w.find('[aria-label="Samarkan kembali paragraf ini"]').exists()).toBe(true)
    expect(w.find('header').text()).toContain('tidak ada paragraf disamarkan')
  })

  it('tombol di tiap paragraf menyamarkannya kembali', async () => {
    serve()
    const w = await open()
    await hiddenButtons(w)[0].trigger('click')
    await w.find('[aria-label="Samarkan kembali paragraf ini"]').trigger('click')
    expect(hiddenButtons(w)).toHaveLength(1)
  })

  it('tombol di bilah atas menutup semua paragraf yang sudah dibuka di bab itu', async () => {
    serve({ paragraphs: [para(0, 1, 'Satu.', { sexual: 0.9 }), para(1, 1, 'Dua.', { sexual: 0.9 }), para(2, 2, 'Aman.')] })
    const w = await open()
    await hiddenButtons(w)[0].trigger('click')
    await hiddenButtons(w)[0].trigger('click')
    const closeAll = buttonByText(w, 'Samarkan lagi (2)')
    expect(closeAll).toBeTruthy()
    await closeAll.trigger('click')
    expect(hiddenButtons(w)).toHaveLength(2)
    expect(buttonByText(w, 'Samarkan lagi (')).toBeUndefined()
  })

  it('berganti bab menyamarkan ulang paragraf yang tadi dibuka', async () => {
    serve()
    const w = await open()
    await hiddenButtons(w)[0].trigger('click')
    expect(hiddenButtons(w)).toHaveLength(0)
    await buttonByText(w, 'Bab berikutnya').trigger('click')
    expect(bodyText(w)).toContain('Bab Dua')
    await buttonByText(w, 'Sebelumnya').trigger('click')
    expect(hiddenButtons(w)).toHaveLength(1)
  })
})

describe('tombol Safe Mode', () => {
  it('menonaktifkan penyamaran dan mengaktifkannya lagi', async () => {
    serve()
    const w = await open()
    const toggle = buttonByText(w, 'Safe Mode aktif')
    await toggle.trigger('click')
    expect(hiddenButtons(w)).toHaveLength(0)
    expect(w.find('header').text()).toContain('Safe Mode nonaktif')
    expect(w.text()).toContain('Adegan intim di sini.')
    await buttonByText(w, 'Safe Mode nonaktif').trigger('click')
    expect(hiddenButtons(w)).toHaveLength(1)
  })

  it('mengingat pilihan Safe Mode di penyimpanan browser', async () => {
    serve()
    const w = await open()
    await buttonByText(w, 'Safe Mode aktif').trigger('click')
    expect(JSON.parse(localStorage.getItem('narative_reader')).safeMode).toBe(false)
    w.unmount()
    const again = await open()
    expect(hiddenButtons(again)).toHaveLength(0)
  })

  it('tetap berfungsi bila penyimpanan browser tidak tersedia', async () => {
    serve()
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('diblokir')
    })
    const w = await open()
    await buttonByText(w, 'Safe Mode aktif').trigger('click')
    expect(hiddenButtons(w)).toHaveLength(0)
    vi.restoreAllMocks()
  })
})

describe('profil sensitivitas personal', () => {
  it('memakai ambang pengguna untuk kekerasan dan bahasa kasar', async () => {
    serve({ sensitivity: { thresholds: { profanity: 0.4, sexual: 0.3, violence: 0.7 } } })
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(2)
    const violent = hiddenButtons(w).find((b) => b.text().includes('Konten sensitif disamarkan'))
    expect(violent.attributes('aria-label')).toBe('Paragraf sensitif disamarkan. Ketuk untuk menampilkan.')
  })

  it('tidak menyamarkan jenis konten yang ambangnya null', async () => {
    serve({ sensitivity: { thresholds: { profanity: null, sexual: null, violence: null } } })
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(0)
  })

  it('kembali ke profil standar bila profil gagal dimuat', async () => {
    serve({ sensitivity: new Error('jaringan putus') })
    const w = await open()
    expect(hiddenButtons(w)).toHaveLength(1)
    expect(hiddenButtons(w)[0].text()).toContain('Adegan seksual disamarkan')
  })
})

describe('mode baca untuk dokumen yang bukan novel', () => {
  it('terkunci dengan pesan bukan novel, bukan belum selesai dianalisis', async () => {
    serve({ doc: { id: 1, title: 'Makalah', status: 'not_novel' }, paragraphs: [] })
    const w = await open()
    expect(w.text()).toContain('Dokumen ini bukan novel')
    expect(w.text()).not.toContain('belum selesai dianalisis')
  })
})

describe('keadaan halaman', () => {
  it('menampilkan pesan bila analisis belum selesai', async () => {
    serve({ doc: { id: 1, title: 'Buku Uji', status: 'analyzing' } })
    const w = await open()
    expect(w.text()).toContain('E-book ini belum selesai dianalisis')
    expect(hiddenButtons(w)).toHaveLength(0)
  })

  it('menampilkan pesan dokumen tidak ditemukan dengan tombol coba lagi', async () => {
    get.mockImplementation(async () => {
      const err = new Error('404')
      err.response = { status: 404 }
      throw err
    })
    const w = await open()
    expect(w.text()).toContain('Dokumen tidak ditemukan.')
    expect(buttonByText(w, 'Coba lagi')).toBeTruthy()
  })

  it('menampilkan pesan galat umum bila server tidak terjangkau', async () => {
    get.mockImplementation(async () => {
      throw new Error('putus')
    })
    const w = await open()
    expect(w.text()).toContain('Gagal memuat teks e-book.')
  })

  it('menonaktifkan tombol bab sebelumnya di bab pertama dan berikutnya di bab terakhir', async () => {
    serve()
    const w = await open()
    expect(w.findAll('nav button')[0].attributes('disabled')).toBeDefined()
    expect(w.findAll('nav button')[1].attributes('disabled')).toBeUndefined()
    await buttonByText(w, 'Bab berikutnya').trigger('click')
    expect(w.findAll('nav button')[0].attributes('disabled')).toBeUndefined()
    expect(w.findAll('nav button').at(-1).attributes('disabled')).toBeDefined()
  })
})

function md(idx, chapter_no, markdown, text, extra = {}) {
  return { ...para(idx, chapter_no, text, extra), markdown, kind: extra.kind ?? 'p' }
}

describe('teks Markdown', () => {
  const MARKDOWN_PARAGRAPHS = [
    md(0, 1, 'Kata **penting** dan _miring_ di sini.', 'Kata penting dan miring di sini.'),
    md(1, 1, '### Sub bagian', 'Sub bagian', { kind: 'h' }),
    md(2, 1, '- butir pertama yang panjang', 'butir pertama yang panjang', { kind: 'li' }),
    md(3, 1, '> kutipan yang cukup panjang', 'kutipan yang cukup panjang', { kind: 'quote' }),
    para(4, 1, 'Paragraf lama tanpa markdown.'),
  ]

  it('menampilkan huruf tebal dan miring', async () => {
    serve({ paragraphs: MARKDOWN_PARAGRAPHS })
    const w = await open()
    const first = w.find('article .md-block')
    expect(first.find('strong').text()).toBe('penting')
    expect(first.find('em').text()).toBe('miring')
  })

  it('menampilkan subjudul, daftar, dan kutipan', async () => {
    serve({ paragraphs: MARKDOWN_PARAGRAPHS })
    const w = await open()
    expect(w.find('article h3').text()).toBe('Sub bagian')
    expect(w.find('article ul li').text()).toBe('butir pertama yang panjang')
    expect(w.find('article blockquote').text()).toBe('kutipan yang cukup panjang')
  })

  it('menampilkan paragraf lama tanpa markdown sebagai teks biasa', async () => {
    serve({ paragraphs: MARKDOWN_PARAGRAPHS })
    const w = await open()
    const plain = w.findAll('article p.para').find((p) => p.text() === 'Paragraf lama tanpa markdown.')
    expect(plain).toBeTruthy()
    expect(plain.classes()).toContain('whitespace-pre-line')
  })

  it('memberi huruf kapital awal pada paragraf terlihat pertama yang berformat', async () => {
    serve({ paragraphs: MARKDOWN_PARAGRAPHS })
    const w = await open()
    expect(w.find('article .md-block').classes()).toContain('drop-cap')
  })

  it('menampilkan HTML mentah dari isi buku sebagai teks', async () => {
    serve({ paragraphs: [md(0, 1, '<script>alert(1)</script> halo dunia yang indah', '<script>alert(1)</script> halo dunia yang indah')] })
    const w = await open()
    expect(w.find('article script').exists()).toBe(false)
    expect(bodyText(w)).toContain('<script>alert(1)</script>')
  })

  it('tidak menampilkan tautan dan gambar dari isi buku', async () => {
    serve({ paragraphs: [md(0, 1, 'Buka [tautan](https://jahat.example) ![gambar](https://jahat.example/a.png) ya', 'Buka tautan ya')] })
    const w = await open()
    expect(w.find('article a').exists()).toBe(false)
    expect(w.find('article img').exists()).toBe(false)
    expect(w.html()).not.toContain('jahat.example')
  })

  describe('bersama Safe Mode', () => {
    const SENSITIVE = [md(0, 1, 'Adegan **intim** yang panjang di sini.', 'Adegan intim yang panjang di sini.', { sexual: 0.9 })]

    it('bayangan buram memakai teks polos, tanpa markdown', async () => {
      serve({ paragraphs: SENSITIVE })
      const w = await open()
      const [hidden] = hiddenButtons(w)
      expect(hidden.find('span[aria-hidden="true"]').text()).toBe('Adegan intim yang panjang di sini.')
      expect(hidden.find('strong').exists()).toBe(false)
    })

    it('setelah dibuka, markdown ditampilkan terformat', async () => {
      serve({ paragraphs: SENSITIVE })
      const w = await open()
      await hiddenButtons(w)[0].trigger('click')
      expect(hiddenButtons(w)).toHaveLength(0)
      expect(w.find('article strong').text()).toBe('intim')
    })

    it('bisa disamarkan kembali', async () => {
      serve({ paragraphs: SENSITIVE })
      const w = await open()
      await hiddenButtons(w)[0].trigger('click')
      await buttonByText(w, 'Samarkan lagi').trigger('click')
      expect(hiddenButtons(w)).toHaveLength(1)
      expect(w.find('article strong').exists()).toBe(false)
    })
  })
})

describe('mode baca berurutan lintas bagian (seri)', () => {
  const PARTS = [
    { id: 11, position: 1, title: 'Bulan Satu' },
    { id: 12, position: 2, title: 'Bulan Dua' },
  ]
  const TEXT = {
    11: [para(0, 1, 'Isi bagian satu bab satu.'), para(1, 2, 'Isi bagian satu bab dua.')],
    12: [para(0, 1, 'Isi bagian dua bab satu.'), para(1, 2, 'Isi bagian dua bab dua.')],
  }
  const httpError = (status, detail) => Object.assign(new Error('x'), { response: { status, data: { detail } } })

  function serveSeries({ whole = { name: 'Trilogi Bulan', parts: PARTS }, wholeError = null, failPart = null, text = TEXT } = {}) {
    get.mockImplementation(async (url) => {
      if (url === '/collections/4/whole') {
        if (wholeError) throw wholeError
        return { data: whole }
      }
      if (url === '/sensitivity') return { data: { thresholds: STANDARD } }
      const m = url.match(/^\/documents\/(\d+)(\/chapters|\/paragraphs)?$/)
      if (!m) throw new Error(`url tak terduga: ${url}`)
      if (failPart && String(failPart) === m[1]) throw new Error('mati')
      if (m[2] === '/chapters') return { data: CHAPTERS }
      if (m[2] === '/paragraphs') return { data: text[m[1]] }
      return { data: { id: Number(m[1]), title: PARTS.find((p) => p.id === Number(m[1])).title, status: 'done' } }
    })
  }

  async function openSeries() {
    const wrapper = mount(ReadingModePage, {
      props: { series: '4' },
      global: { stubs: { Icon: true, RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } } },
    })
    await flushPromises()
    return wrapper
  }

  const click = async (w, name) => {
    await w.find(`[data-test="${name}"]`).trigger('click')
    await flushPromises()
  }

  it('memuat semua bagian sekaligus dan menjadikannya satu naskah berurutan', async () => {
    serveSeries()
    const w = await openSeries()
    expect(get).toHaveBeenCalledWith('/collections/4/whole')
    expect(get).toHaveBeenCalledWith('/documents/11/paragraphs')
    expect(get).toHaveBeenCalledWith('/documents/12/paragraphs')
    expect(w.text()).toContain('Trilogi Bulan')
    expect(w.text()).toContain('Bab 1 dari 4')
    expect(bodyText(w)).toContain('Isi bagian satu bab satu.')
  })

  it('tiap bab diberi penanda bagian asalnya', async () => {
    serveSeries()
    const w = await openSeries()
    expect(w.find('[data-test="part-marker"]').text()).toContain('Bagian 1 dari 2 · Bulan Satu')
    expect(w.find('[data-test="part-label"]').text()).toBe('Bagian 1 dari 2: Bulan Satu')
    await click(w, 'next')
    expect(w.find('[data-test="part-marker"]').text()).toContain('Bulan Satu')
    await click(w, 'next')
    expect(w.text()).toContain('Bab 3 dari 4')
    expect(w.find('[data-test="part-marker"]').text()).toContain('Bagian 2 dari 2 · Bulan Dua')
    expect(bodyText(w)).toContain('Isi bagian dua bab satu.')
  })

  it('daftar bab dikelompokkan per bagian', async () => {
    serveSeries()
    const w = await openSeries()
    const groups = w.findAll('select optgroup')
    expect(groups.map((g) => g.attributes('label'))).toEqual(['Bagian 1: Bulan Satu', 'Bagian 2: Bulan Dua'])
    expect(w.findAll('select option')).toHaveLength(4)
  })

  it('memilih bab dari daftar langsung lompat ke bagian lain', async () => {
    serveSeries()
    const w = await openSeries()
    await w.find('select').setValue('4')
    expect(bodyText(w)).toContain('Isi bagian dua bab dua.')
    expect(w.find('[data-test="part-marker"]').text()).toContain('Bulan Dua')
  })

  it('tombol kiri nonaktif di bab pertama dan aktif setelahnya', async () => {
    serveSeries()
    const w = await openSeries()
    expect(w.find('[data-test="prev"]').attributes('disabled')).toBeDefined()
    await click(w, 'next')
    await click(w, 'next')
    await click(w, 'prev')
    expect(w.text()).toContain('Bab 2 dari 4')
  })

  it('di bab terakhir tombol berubah menjadi selesai menuju Buku Utuh', async () => {
    serveSeries()
    const w = await openSeries()
    await click(w, 'next')
    await click(w, 'next')
    await click(w, 'next')
    expect(w.find('[data-test="next"]').exists()).toBe(false)
    expect(JSON.parse(w.find('[data-test="finish"]').attributes('data-to'))).toEqual({ name: 'whole', params: { id: '4' } })
  })

  it('paragraf yang dibuka di satu bagian tidak membuka paragraf bernomor sama di bagian lain', async () => {
    const text = {
      11: [para(0, 1, 'Intim satu.', { sexual: 0.9 }), para(1, 2, 'Aman.')],
      12: [para(0, 1, 'Intim dua.', { sexual: 0.9 }), para(1, 2, 'Aman dua.')],
    }
    serveSeries({ text })
    const w = await openSeries()
    await hiddenButtons(w)[0].trigger('click')
    expect(hiddenButtons(w)).toHaveLength(0)
    await w.find('select').setValue('3')
    expect(hiddenButtons(w)).toHaveLength(1)
  })

  it('seri satu bagian tetap berfungsi', async () => {
    serveSeries({ whole: { name: 'Seri Mini', parts: [PARTS[0]] } })
    const w = await openSeries()
    expect(w.text()).toContain('Bab 1 dari 2')
    await click(w, 'next')
    expect(w.find('[data-test="finish"]').exists()).toBe(true)
  })

  it('seri tidak ditemukan', async () => {
    serveSeries({ wholeError: httpError(404, 'Koleksi tidak ditemukan.') })
    const w = await openSeries()
    expect(w.find('[data-test="read-error"]').text()).toBe('Seri tidak ditemukan.')
    expect(w.find('[data-test="back-whole"]').exists()).toBe(true)
  })

  it('409 menampilkan pesan server', async () => {
    serveSeries({ wholeError: httpError(409, 'Buku Utuh bisa disusun setelah semua bagian selesai dianalisis. Belum selesai: B.') })
    const w = await openSeries()
    expect(w.find('[data-test="read-error"]').text()).toContain('Belum selesai: B.')
  })

  it('403 menampilkan pesan server', async () => {
    serveSeries({ wholeError: httpError(403, 'Fitur ini khusus pengguna High Tier.') })
    const w = await openSeries()
    expect(w.find('[data-test="read-error"]').text()).toBe('Fitur ini khusus pengguna High Tier.')
  })

  it('gagal memuat salah satu bagian menampilkan galat', async () => {
    serveSeries({ failPart: 12 })
    const w = await openSeries()
    expect(w.find('[data-test="read-error"]').text()).toBe('Gagal memuat teks e-book.')
  })

  it('mode buku biasa tidak menampilkan penanda bagian', async () => {
    serve()
    const w = await open()
    expect(w.find('[data-test="part-label"]').exists()).toBe(false)
    expect(w.find('[data-test="part-marker"]').exists()).toBe(false)
    expect(w.text()).not.toContain('Lanjut ke bagian berikutnya')
  })
})
