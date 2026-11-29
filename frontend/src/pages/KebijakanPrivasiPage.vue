<script setup>
const SECTIONS = [
  {
    id: 'data',
    title: 'Data yang kami simpan',
    items: [
      'Akun: nama, alamat email, dan kata sandi (disimpan dalam bentuk hash, bukan teks asli), paket yang kamu pakai beserta masa berlakunya.',
      'E-book: teks hasil bacaan dari berkas yang kamu unggah (bab dan paragraf), hasil analisisnya, rangkuman, tokoh, serta cover dan foto tokoh yang kamu unggah sendiri. Berkas aslinya tidak disimpan.',
      'Pembayaran: nomor pesanan, jenis dan nominal, metode, status, dan waktunya, beserta riwayat kejadian pembayaran. Data kartu tidak pernah kami simpan.',
    ],
  },
  {
    id: 'pihak-ketiga',
    title: 'Pemrosesan oleh pihak ketiga',
    items: [
      'Isi e-book dikirim ke penyedia layanan AI agar bisa dianalisis, dirangkum, dan dikenali tokohnya. Bagian yang bernuansa seksual disamarkan sebelum dikirim sejauh sistem mampu mendeteksinya. Bagian dokumen yang perlu dibaca secara khusus juga diproses oleh penyedia layanan AI yang sama.',
      'Pembayaran diproses oleh Midtrans. Kami hanya menerima status dan nominal pembayaranmu.',
      'Email dikirim lewat layanan pengirim email yang dikonfigurasi pengelola.',
    ],
  },
  {
    id: 'admin',
    title: 'Apa yang bisa dilihat pengelola (admin)',
    items: [
      'Statistik berupa angka (jumlah akun, pendapatan, status e-book) tanpa identitas.',
      'Daftar dan riwayat pembayaran dengan nama dan email pembeli, sebagai bukti bila ada masalah pembayaran.',
      'Pencarian akun hanya bisa dilakukan dengan alamat email yang persis; hasilnya disamarkan. Pengelola bisa menangguhkan akun dengan alasan tertulis, dan setiap penangguhan atau pengaktifan kembali tercatat dalam log serta diberitahukan ke pemilik akun lewat email.',
      'Pengelola tidak membuka isi e-book atau hasil analisis per orang lewat panel admin.',
    ],
  },
  {
    id: 'penghapusan',
    title: 'Penghapusan',
    items: [
      'Menghapus e-book menghapus isinya secara permanen. Yang tersisa hanya catatan bahwa penghapusan terjadi (jumlah halaman, status, dan rating), tanpa judul atau isi.',
      'Menghapus akun menghapus semua e-book, koleksi, dan pengaturanmu secara permanen, lalu nama dan email akun diganti nama samaran sehingga tidak bisa dikaitkan denganmu lagi. Riwayat pembayaran tetap disimpan sebagai bukti transaksi dan hanya terhubung ke akun samaran itu.',
      'Paket berbayar yang masih berlaku hangus saat akun dihapus, tanpa pengembalian dana. Akun yang sudah dihapus tidak bisa dipulihkan.',
    ],
  },
  {
    id: 'email',
    title: 'Email yang kami kirim',
    items: [
      'Kode verifikasi pendaftaran dan kode atur ulang kata sandi.',
      'Invoice setelah pembayaran berhasil dan pengingat saat paket berbayarmu hampir berakhir.',
      'Pemberitahuan bila akunmu ditangguhkan atau diaktifkan kembali.',
      'Kami tidak mengirim email promosi.',
    ],
  },
]
</script>

<template>
  <div class="container-page max-w-3xl space-y-8 py-12">
    <header class="space-y-2">
      <p class="eyebrow">Kebijakan</p>
      <h1 class="text-3xl leading-tight font-semibold sm:text-4xl">Kebijakan privasi</h1>
      <p class="text-sm text-muted">Diperbarui 26 November 2026. Halaman ini menjelaskan cara kerja sistem NARAtive, proyek mata kuliah IPPL, dan bukan nasihat hukum.</p>
    </header>

    <nav class="card space-y-1 p-5" aria-label="Isi halaman">
      <p class="text-sm font-semibold text-navy">Isi</p>
      <ul class="space-y-1 text-sm">
        <li v-for="s in SECTIONS" :key="s.id"><a :href="`#${s.id}`" class="text-navy underline decoration-dotted underline-offset-4 hover:text-lavender">{{ s.title }}</a></li>
      </ul>
    </nav>

    <section v-for="s in SECTIONS" :id="s.id" :key="s.id" data-test="policy-section" class="card space-y-3 p-6">
      <h2 class="text-xl font-semibold">{{ s.title }}</h2>
      <ul class="list-disc space-y-2 pl-5 text-[15px] leading-relaxed text-ink">
        <li v-for="(item, i) in s.items" :key="i">{{ item }}</li>
      </ul>
    </section>

    <p class="text-sm text-muted">Hasil analisis adalah prediksi model dan bukan pengganti penilaian manusia.</p>
  </div>
</template>
