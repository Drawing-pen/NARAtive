from kasus import G, M

PUB = "Halaman publik"
DFT = "Daftar dan verifikasi"
MSK = "Masuk dan keluar"
LUP = "Lupa kata sandi"
UNG = "Unggah e-book"
HSL = "Hasil analisis"
BAC = "Mode baca"
RNG = "Rangkuman"
TOK = "Tokoh dan relasi"
SER = "Seri e-book"
HGH = "Fitur High"
BYR = "Berlangganan dan bayar"
INV = "Invoice dan riwayat"
PRO = "Profil"
ADM = "Admin"
CRN = "Penjadwal dan email"
MOB = "Tampilan mobile"
ANI = "Animasi"
SEC = "Keamanan dasar"
REL = "Keandalan"

BLACKBOX_UI = [
    G("K. Halaman publik dan navigasi (di web final, tanpa login)"),
    M(PUB, "Buka beranda dan periksa isinya", "Buka https://narativedef.netlify.app dalam jendela baru (tanpa login)", "Beranda tampil dengan menu Beranda, Koleksi, Berlangganan, tombol Masuk dan Daftar, contoh hasil analisis, dan footer"),
    M(PUB, "Backend hidup", "Buka https://narative-api-ipl26.fly.dev/health", "Tampil {\"status\":\"ok\"}. Bila 502, tunggu 10 detik lalu muat ulang (mesin baru bangun)"),
    M(PUB, "Buka halaman Kebijakan privasi dari footer", "Klik 'Kebijakan privasi' di footer, tanpa login", "Halaman terbuka tanpa diminta masuk; ada 5 bagian (Data yang kami simpan, Pemrosesan oleh pihak ketiga, Apa yang bisa dilihat pengelola, Penghapusan, Email yang kami kirim); daftar isi menaut ke tiap bagian; tidak ada kata OCR, scan, atau gambar; tidak ada alamat kontak karangan"),
    M(PUB, "Halaman Berlangganan untuk tamu", "Klik menu Berlangganan tanpa login", "Tampil tiga paket (Standard, Middle, High) dengan batas dan fitur masing-masing dan tombol 'Masuk untuk memilih paket'; harga belum tampil sebelum masuk"),
    M(PUB, "Harga paket tampil setelah masuk", "Masuk dengan akun uji lalu buka Berlangganan", "Harga Middle Rp29.000 dan High Rp59.000 untuk 30 hari tampil, serta analisis tambahan Rp5.000 per analisis"),
    M(PUB, "Halaman yang tidak ada", "Buka https://narativedef.netlify.app/halaman-ngawur", "Tampil halaman 'tidak ditemukan' dengan tombol 'Ke Koleksi' yang membuka Koleksi"),
    M(PUB, "Halaman terlindungi memaksa masuk", "Tanpa login buka /koleksi, /profil, /admin", "Dialihkan ke /masuk dengan alamat tujuan terbawa (?next=...)"),
    M(PUB, "Setelah masuk, kembali ke halaman tujuan", "Dari kasus di atas, masuk dengan akun uji 1", "Diarahkan ke halaman yang tadi dituju (mis. Koleksi)"),

    G("L. Daftar, verifikasi email, masuk, lupa kata sandi"),
    M(DFT, "Daftar dengan data benar", "Username 'Penguji Satu', email namamu+uji1@gmail.com, sandi 'sandi-uji-123' lalu 'Kirim kode verifikasi'", "Layar berganti ke kolom kode 6 angka dengan tombol 'Verifikasi dan daftar', 'Kirim ulang kode' (hitung mundur 60 detik), dan 'Ubah email atau data'; email berisi kode masuk ke kotak masuk", "Gunakan akun ini sebagai akun uji Standard"),
    M(DFT, "Verifikasi dengan kode benar", "Masukkan kode 6 angka dari email", "Akun terbuat, langsung masuk, diarahkan ke Koleksi yang masih kosong dengan ajakan unggah"),
    M(DFT, "Kode salah", "Daftar dengan email +uji9, masukkan kode 000000", "Pesan 'Kode verifikasi salah.' dan tetap di layar kode"),
    M(DFT, "Kode salah 5 kali", "Masukkan kode salah 5 kali berturut-turut", "Kali ke-5 muncul 'Terlalu banyak percobaan. Mulai pendaftaran lagi.' dan kembali ke form"),
    M(DFT, "Kirim ulang kode", "Tekan 'Kirim ulang kode' sebelum 60 detik, lalu sesudahnya", "Sebelum 60 detik tombol nonaktif; sesudahnya kode baru dikirim dan kode lama tidak dipakai lagi"),
    M(DFT, "Email sudah terdaftar", "Daftar dengan email +uji1 yang sudah terdaftar", "Pesan 'Email sudah terdaftar. Silakan masuk.' dan tidak ada email baru"),
    M(DFT, "Isian tidak valid (nilai batas)", "Coba satu per satu: username kosong; username 51 karakter; sandi 7 karakter; sandi 73 karakter; email 'bukan-email'", "Setiap kasus ditolak dengan pesan yang jelas dan tidak ada kode terkirim; username 50 karakter dan sandi 8 karakter diterima"),
    M(DFT, "Ubah email atau data setelah layar kode", "Tekan 'Ubah email atau data'", "Kembali ke form dengan isian tetap terisi"),
    M(MSK, "Masuk berhasil", "Email +uji1, sandi benar", "Masuk dan diarahkan ke Koleksi; nama dan avatar inisial tampil di header"),
    M(MSK, "Masuk gagal", "Email +uji1 dengan sandi salah; lalu email yang tidak terdaftar", "Kedua kali pesan sama: 'Email atau kata sandi salah.'"),
    M(MSK, "Halaman masuk saat sudah login", "Saat login buka /masuk dan /daftar", "Dialihkan ke Koleksi"),
    M(MSK, "Keluar", "Klik Keluar di header atau sidebar", "Kembali ke beranda; membuka /koleksi kembali meminta masuk"),
    M(MSK, "Sesi berakhir", "Saat login buka alat pengembang peramban, hapus data situs, lalu muat ulang /koleksi", "Dialihkan ke halaman masuk, tanpa galat tampil"),
    M(LUP, "Atur ulang kata sandi", "Di /lupa-sandi isi email +uji1, ambil kode dari email, isi sandi baru 'sandi-baru-456'", "Kode terkirim, sandi baru berlaku dan langsung masuk; sandi lama tidak bisa dipakai lagi"),
    M(LUP, "Email tidak terdaftar pada lupa kata sandi", "Isi email yang tidak pernah mendaftar", "Pesan 'Email ini belum pernah terdaftar.' di bawah kolom email, tidak ada layar kode, dan tidak ada email terkirim"),
    M(LUP, "Kode atur ulang salah atau terpakai", "Pakai kode salah; pakai kode yang sama dua kali", "Ditolak dengan pesan; kode hanya bisa dipakai sekali"),

    G("M. Unggah e-book (akun Standard: batas 50 halaman, 3 analisis per bulan, 3 e-book aktif)"),
    M(UNG, "Unggah EPUB novel dan lihat progres", "Koleksi, pilih Frankenstein.epub", "Kartu buku muncul, progres bar naik 0 sampai 100% (membaca atau antre lalu analisis), akhirnya berstatus selesai dengan rating", "Bila analisis lama, jangan tutup tab; boleh muat ulang, progres lanjut"),
    M(UNG, "Tidak ada pilihan atau istilah OCR di layar unggah", "Lihat semua teks di halaman Koleksi dan dialog unggah", "Tidak ada kata OCR, scan, atau pilihan mesin"),
    M(UNG, "Unggah PDF novel kecil (≤ 50 halaman)", "Siapkan PDF ≤ 50 halaman (mis. cetak 20 halaman pertama Tere_Liye_Matahari.pdf.pdf ke PDF) lalu unggah", "Kartu menampilkan 'Membaca halaman X dari N', lalu antre, dianalisis, dan selesai"),
    M(UNG, "Format tidak didukung", "Unggah berkas catatan.txt", "Pesan 'Format file tidak didukung. Unggah file berformat PDF atau EPUB.'"),
    M(UNG, "PDF melebihi batas halaman (nilai batas 51)", "Standard mengunggah Tere_Liye_Matahari.pdf.pdf (255 halaman)", "Ditolak dengan pesan 'Batas halaman tercapai: file ini 255 halaman, paket Standard maksimal 50 halaman per unggahan...' dan ada tautan 'Lihat paket'; kuota tidak berkurang"),
    M(UNG, "Dokumen bukan novel (artikel ilmiah)", "Unggah 'Comparison of Machine Learning and AutoML Algorithms for Android Malware Detection.pdf'", "Kartu berstatus bukan novel tanpa rating; halaman awal menyatakan dokumen bukan novel; menu Rangkuman, Tokoh, Relasi, dan Mode baca terkunci; kuota analisis bulan ini tidak berkurang (cek di Profil)"),
    M(UNG, "PDF tulisan tangan atau hasil scan", "Unggah '11241076_Wajib Tulis DML.pdf'", "Berkas terbaca (tidak gagal mutu) dan dinilai sebagai bukan novel karena tugas kuliah; tidak ada kuota terpakai", "Hasil pembacaan scan bergantung layanan AI; catat bila gagal mutu"),
    M(UNG, "Unggah beberapa berkas sekaligus", "Pilih 2 EPUB sekaligus", "Diunggah berurutan dan setelah ≥ 2 berhasil ditawarkan membuat seri"),
    M(UNG, "Batas kuota bulanan Standard (nilai batas 3 lalu 4)", "Selesaikan 3 analisis dalam bulan yang sama lalu coba unggah ke-4", "Ke-4 ditolak: 'Kuota analisis bulan ini habis (3 per bulan)...' lengkap dengan tanggal reset (tanggal 1 bulan depan)", "Lakukan setelah kasus lain yang membutuhkan Standard"),
    M(UNG, "Batas e-book aktif Standard (nilai batas 3 lalu 4)", "Saat sudah ada 3 e-book aktif, coba unggah ke-4", "Ditolak: 'Koleksi aktif penuh: paket Standard maksimal 3 e-book...'; hapus satu e-book lalu bisa unggah lagi bila kuota masih ada"),
    M(UNG, "EPUB berisi konten dewasa", "Unggah FannyHill.epub (akun Middle atau High agar tidak terkena batas)", "Analisis selesai dengan rating Explicit (21+) dan persentase konten dewasa tinggi"),

    G("N. Hasil analisis, judul, dan hapus"),
    M(HSL, "Halaman hasil menampilkan rating, usia, persen konten dewasa, bobot cerita", "Buka e-book yang sudah selesai", "Rating (General/Teen/Mature/Explicit) dengan rentang usia sesuai tabel (Semua umur, 13+, 17+, 21+), persentase, bobot cerita dengan catatan, tanpa data tiruan"),
    M(HSL, "Rincian rating terkunci untuk Standard", "Standard membuka halaman hasil", "Kartu 'Rincian rating' terkunci dengan ajakan ke paket; tidak ada angka tiruan"),
    M(HSL, "Rincian rating terbuka untuk Middle atau High", "Akun Middle membuka halaman hasil", "Muncul persentase dan jumlah paragraf per dimensi (kekerasan, konten seksual, bahasa kasar) beserta alasan rating"),
    M(HSL, "Ubah judul (nilai batas)", "Ubah judul menjadi: 'A'; 255 karakter; kosong; 256 karakter", "1 dan 255 karakter berhasil; kosong 'Judul tidak boleh kosong.'; 256 karakter ditolak; batal memakai judul lama"),
    M(HSL, "Halaman hasil memperbarui sendiri saat analisis berjalan", "Buka e-book yang baru diunggah", "Tampilan berganti ke hasil tanpa perlu muat ulang manual"),
    M(HSL, "E-book orang lain tidak bisa dibuka", "Login akun uji 1, ubah angka id pada alamat /buku/ID menjadi id e-book akun lain atau 99999", "Tampil 'Dokumen tidak ditemukan' dengan tombol kembali ke koleksi; tidak ada data akun lain"),
    M(HSL, "Hapus e-book: batal lalu konfirmasi", "Klik hapus di kartu buku, pilih Batal; ulangi lalu konfirmasi", "Batal tidak mengubah apa pun; konfirmasi menghapus e-book dari Koleksi"),

    G("O. Mode baca dan Safe Mode"),
    M(BAC, "Membaca per bab", "Buka Mode baca, ganti bab, ubah ukuran dan jenis huruf, muat ulang halaman", "Teks per bab tampil rapi; pilihan huruf tersimpan setelah muat ulang"),
    M(BAC, "Safe Mode menyamarkan paragraf seksual", "Buka FannyHill.epub di Mode baca dengan Safe Mode aktif", "Paragraf seksual tampil buram dengan 'Ketuk untuk menampilkan'; keterangan menyebut jumlah paragraf yang disamarkan di bab itu"),
    M(BAC, "Ketuk membuka satu paragraf, samarkan lagi, ganti bab", "Ketuk paragraf buram; tekan 'Samarkan lagi'; pindah bab", "Paragraf terbuka satu per satu; 'Samarkan lagi' menutup yang sudah dibuka; berpindah bab menyamarkan ulang"),
    M(BAC, "Safe Mode dimatikan", "Matikan tombol Safe Mode", "Semua paragraf tampil tanpa penyamaran; pilihan tersimpan setelah muat ulang"),
    M(BAC, "Buku bukan novel tidak bisa dibaca", "Buka e-book berstatus bukan novel", "Mode baca terkunci dan menjelaskan dokumen bukan novel"),

    G("P. Rangkuman, tokoh, dan relasi (Standard terkunci, Middle ke atas terbuka)"),
    M(RNG, "Rangkuman terkunci untuk Standard", "Standard membuka halaman Rangkuman", "Kartu terkunci dengan tautan 'Lihat paket'; tidak ada tombol buat"),
    M(RNG, "Membuat rangkuman (Middle)", "Akun Middle: Rangkuman lalu buat rangkuman", "Progres kemajuan bab tampil, lalu rangkuman keseluruhan dan per bab dalam Bahasa Indonesia"),
    M(RNG, "Buat ulang rangkuman", "Tekan 'Buat ulang'", "Proses dari awal dan hasil baru; hasil lama tidak hilang bila gagal"),
    M(TOK, "Tokoh terkunci untuk Standard", "Standard membuka halaman Tokoh dan Relasi", "Kartu terkunci, ada tautan ke paket"),
    M(TOK, "Deteksi tokoh (Middle)", "Buka Tokoh pada novel yang sudah selesai", "'Sedang mendeteksi tokoh' lalu kartu tokoh terurut sering disebut dengan nama, 'Juga disebut', deskripsi; ada catatan keterbatasan AI"),
    M(TOK, "Relasi tokoh dengan slider bab", "Buka Relasi; geser slider; tekan Putar", "Graf berubah per bab dengan animasi; Putar maju satu bab tiap 1,2 detik; legenda hanya memuat jenis yang tampil"),
    M(TOK, "Panel detail tokoh", "Klik satu simpul tokoh", "Panel menampilkan foto atau inisial, nama, biodata, dan tokoh terhubung; Tutup membatalkan pilihan"),
    M(TOK, "Deteksi ulang tokoh", "Tekan 'Deteksi ulang'", "Seluruh deteksi diulang dan hasil baru tampil"),

    G("Q. Seri e-book"),
    M(SER, "Membuat seri dari dua e-book", "Koleksi, buat seri, pilih 2 e-book, beri nama, urutkan, simpan", "Kartu seri muncul dengan urutan sesuai; e-book terkait berada di dalam seri"),
    M(SER, "Nilai batas seri: 1 e-book dan nama kosong", "Coba buat seri dari 1 e-book; coba nama kosong", "Ditolak (minimal 2 e-book); 'Nama koleksi tidak boleh kosong.'"),
    M(SER, "Ubah, pindahkan, dan bubarkan seri", "Ubah urutan; pindahkan satu e-book ke seri lain; bubarkan seri", "Urutan tersimpan; seri yang kosong hilang; membubarkan tidak menghapus e-book"),

    G("R. Fitur khusus High (butuh paket High: sensitivitas, cover, foto, unduh PDF)"),
    M(HGH, "Sensitivitas terkunci untuk non-High", "Standard atau Middle buka /buku/ID/sensitivitas", "Halaman terkunci dengan ajakan ke paket"),
    M(HGH, "Atur sensitivitas (High)", "High: geser ambang bahasa kasar, seksual, kekerasan; ada pilihan 'tidak disamarkan'; simpan; buka Mode baca", "Nilai tersimpan, pratinjau berubah, Safe Mode mengikuti ambang pribadi; Kembalikan ke standar mengembalikan ambang bawaan"),
    M(HGH, "Ganti cover (High): format dan ukuran", "Unggah cover JPG; coba GIF; coba JPG > 2 MB", "JPG diterima dan tampil di kartu buku; GIF ditolak 'Format gambar tidak didukung. Gunakan JPG, PNG, atau WebP.'; > 2 MB ditolak 'Ukuran gambar maksimal 2 MB.'"),
    M(HGH, "Ganti foto tokoh (High)", "Pada halaman Tokoh unggah foto", "Foto tampil sebagai avatar di kartu dan di graf relasi; 'Kembalikan ke bawaan' menghapusnya"),
    M(HGH, "Ganti cover dan foto terkunci untuk non-High", "Akun Middle lihat tombol ganti cover", "Tombol terkunci dengan tautan ke paket"),
    M(HGH, "Unduh hasil sebagai PDF (High)", "Tekan Unduh PDF pada e-book selesai", "PDF terunduh berisi ringkasan rating, rangkuman bila ada, dan teks per bab dengan paragraf sensitif disorot; Middle melihat tombol terkunci"),

    G("S. Berlangganan dan pembayaran Midtrans sandbox (akun uji 2)"),
    M(BYR, "Lihat paket dan kuota sendiri", "Login akun uji 2, buka Berlangganan", "Tampil paket aktif Standard, pemakaian kuota, dan tanggal reset"),
    M(BYR, "Beli paket Middle: jendela pembayaran terbuka otomatis", "Klik beli Middle", "Halaman Bayar menampilkan ringkasan pesanan Rp29.000 dan jendela pembayaran Midtrans terbuka sendiri (tanpa pindah halaman); bila ditutup ada tombol 'Buka pembayaran'"),
    M(BYR, "Bayar lewat simulator Midtrans", "Di jendela, pilih GoPay atau QRIS atau Virtual Account lalu selesaikan lewat simulator sandbox Midtrans", "Status berubah menjadi Dibayar tanpa muat ulang manual; paket Middle aktif 30 hari (cek tanggal berakhir di Profil); email invoice masuk"),
    M(BYR, "Tutup jendela tanpa membayar", "Tutup jendela pembayaran", "Pesanan tetap menunggu; bisa dilanjutkan dari tombol atau dari Profil lalu Riwayat"),
    M(BYR, "Membeli dua kali memakai pesanan yang sama", "Klik beli Middle dua kali berturut-turut tanpa membayar", "Tidak membuat pesanan baru; nomor pesanan sama"),
    M(BYR, "Batalkan pesanan menunggu", "Dari halaman Bayar atau Riwayat tekan batalkan", "Status Dibatalkan; pesanan itu tidak bisa dibayar lagi"),
    M(BYR, "Periksa status pesanan", "Pada Riwayat tekan 'Periksa status' setelah membayar di simulator", "Status diperbarui sesuai Midtrans; bila belum bayar tetap Menunggu"),
    M(BYR, "Beli analisis tambahan: nilai batas jumlah", "Pilih jumlah 1, 10, lalu coba 11 dan 0", "1 dan 10 bisa dibeli dengan harga Rp5.000 per analisis; 11 dan 0 tidak bisa dipilih atau ditolak"),
    M(BYR, "Analisis tambahan dipakai setelah kuota habis", "Setelah membeli, unggah e-book saat kuota bulanan habis", "Unggahan diterima dan sisa analisis tambahan berkurang 1"),
    M(BYR, "Perpanjang saat paket masih aktif", "Beli Middle lagi saat Middle aktif", "Tanggal berakhir bertambah 30 hari dari tanggal berakhir lama (sisa hari tidak hilang)"),
    M(BYR, "Naik ke High saat Middle aktif", "Beli High", "Paket menjadi High; sisa hari terbawa"),
    M(BYR, "Aturan paket: tidak boleh turun, High tidak beli analisis tambahan", "Setelah High, coba beli Middle; coba beli analisis tambahan", "'Kamu sudah memakai paket yang lebih tinggi.' dan 'Paket High tanpa batas analisis, tidak perlu membeli analisis tambahan.'"),

    G("T. Invoice dan riwayat pembayaran"),
    M(INV, "Lihat riwayat pembayaran", "Profil lalu bagian Riwayat", "Daftar pesanan terbaru dulu dengan status, nominal, metode, dan waktu"),
    M(INV, "Lihat invoice pesanan lunas", "Pada pesanan Dibayar tekan 'Lihat invoice'", "Halaman invoice berisi nomor pesanan, nama, email, item, metode pembayaran, total, tanggal, logo NARAtive; tidak ada nomor Virtual Account"),
    M(INV, "Unduh invoice PDF", "Tekan unduh PDF di halaman invoice", "PDF terunduh dengan isi sama dan nama berkas memuat nomor pesanan"),
    M(INV, "Invoice pesanan yang belum lunas atau milik orang lain", "Buka /invoice/NOMOR untuk pesanan menunggu dan untuk nomor akun lain", "Tidak tersedia (pesan bahwa invoice hanya untuk pembayaran berhasil / tidak ditemukan)"),
    M(INV, "Email invoice", "Cek kotak masuk setelah membayar", "Subjek 'Invoice NARAtive NAR-...', ada logo, rincian pesanan, dan tombol 'Lihat invoice'; tidak ada email tagihan terpisah saat checkout"),

    G("U. Profil dan hapus akun"),
    M(PRO, "Halaman profil", "Buka /profil", "Menampilkan nama, email, tanggal bergabung, paket dan masa berlaku, pemakaian kuota, e-book aktif, riwayat"),
    M(PRO, "Ubah nama (nilai batas)", "Ubah nama menjadi 'A', 50 karakter, kosong, 51 karakter", "1 dan 50 karakter diterima; kosong dan 51 ditolak; nama baru tampil di header"),
    M(PRO, "Ganti kata sandi", "Isi sandi lama benar dan baru 'sandi-baru-456' dua kali; lalu coba lama salah, baru sama dengan lama, baru 7 karakter, konfirmasi berbeda", "Berhasil lalu sandi baru dipakai masuk; kasus salah ditolak dengan pesan 'Kata sandi lama salah.' / 'Kata sandi baru harus berbeda dari yang lama.' / pesan batas karakter"),
    M(PRO, "[MERUSAK] Hapus akun uji", "Buat akun uji 5, unggah satu e-book, lakukan satu pembelian sandbox; Profil, Hapus akun, isi sandi", "Sandi salah ditolak 'Kata sandi salah.'; sandi benar mengeluarkan Anda ke beranda; masuk dengan email itu gagal; email itu bisa mendaftar lagi sebagai akun baru dan kosong", "Admin masih melihat transaksi akun itu sebagai 'Akun terhapus'"),

    G("V. Admin (akun uji 3 yang dijadikan admin)"),
    M(ADM, "Admin dibuat lewat perintah", "flyctl ssh console -a narative-api-ipl26 -C \"python -m app.tools.jadikan_admin namamu+uji3@gmail.com\"", "Perintah berhasil; tautan Admin muncul di header setelah login ulang"),
    M(ADM, "Pengguna biasa tidak bisa ke /admin", "Akun uji 1 buka /admin", "Dialihkan ke beranda; tautan Admin tidak tampil di header"),
    M(ADM, "Dasbor menampilkan angka dan grafik", "Admin buka /admin", "Kartu total akun, pendapatan bulan ini, total e-book, mentok kuota; sebaran paket; tiga grafik dengan sumbu dan satuan; tabel transaksi dan e-book; alasan gagal teratas"),
    M(ADM, "Dasbor tanpa data pribadi", "Baca seluruh dasbor tanpa membuka daftar pesanan", "Tidak ada nama, email, judul, atau isi e-book siapa pun"),
    M(ADM, "Filter tahun dan bulan", "Pilih tahun, lalu bulan, lalu kembali ke 30 hari terakhir", "Angka dan grafik menyesuaikan, pilihan bulan nonaktif sebelum tahun dipilih, label periode benar"),
    M(ADM, "Daftar pesanan per status", "Klik baris 'Dibayar', 'Menunggu', dan lainnya di tabel Transaksi", "Daftar pesanan status itu dengan nomor, nominal, metode, pembeli, dan tanda 'Lewat batas waktu' bila perlu"),
    M(ADM, "Periksa dan sinkronkan pembayaran", "Tekan 'Periksa' pada satu pesanan; isi nomor pesanan yang tidak ada", "Hasil dua sisi (NARAtive dan Midtrans), data pembeli, riwayat kejadian; nomor yang tidak ada 'Pesanan tidak ditemukan.'; tombol Sinkronkan hanya muncul bila Midtrans lunas tetapi di sini belum"),
    M(ADM, "Peringatan pesanan perlu dicek", "Buat pesanan menunggu lalu biarkan lewat 15 menit (atau lihat bila ada)", "Muncul baris 'N pesanan menunggu sudah lewat batas waktu.' dengan tombol 'Lihat daftar'; tidak tampil bila 0", "Sulit diuji cepat; boleh dilewati dan ditandai catatan"),
    M(ADM, "Cari akun dengan email persis", "Kelola akun: isi email akun uji 1 persis; lalu hanya sebagian; lalu email asing", "Persis: tampil email dan nama tersamarkan (mis. p***i@e***.com), paket, status Aktif; sebagian dan asing: 'Akun tidak ditemukan.'"),
    M(ADM, "Tombol Tangguhkan menuntut alasan (nilai batas)", "Isi alasan 4 karakter lalu 5 karakter", "Tombol 'Tangguhkan akun' nonaktif untuk 4 karakter dan aktif untuk 5; maksimal 255 karakter"),
    M(ADM, "[MERUSAK] Tangguhkan akun uji", "Tangguhkan akun uji 1 dengan alasan 'Uji penangguhan akun'", "Pesan 'Akun ditangguhkan dan pemiliknya diberi tahu lewat email.'; status berubah Ditangguhkan; log tindakan bertambah; email 'Akunmu di NARAtive ditangguhkan' berisi alasan masuk ke akun uji 1"),
    M(ADM, "Akun yang ditangguhkan tidak bisa masuk", "Akun uji 1 yang sedang masuk memuat ulang halaman; lalu coba masuk lagi", "Sesi lama dikeluarkan; masuk dengan sandi benar: 'Akun ditangguhkan. Hubungi pengelola untuk bantuan.'; sandi salah tetap 'Email atau kata sandi salah.'"),
    M(ADM, "[MERUSAK] Aktifkan kembali akun", "Kelola akun, cari akun uji 1, tekan 'Aktifkan kembali'", "Status Aktif, akun bisa masuk lagi dengan paket dan data utuh, email 'aktif kembali' terkirim, log tindakan bertambah"),
    M(ADM, "Akun admin tidak bisa ditangguhkan", "Cari email akun admin sendiri", "Tampil keterangan 'Akun admin tidak bisa ditangguhkan.' tanpa tombol penangguhan"),
    M(ADM, "Log tindakan admin", "Lihat bagian Log tindakan admin", "Daftar terbaru dulu: jenis tindakan, email tersamarkan, nama admin, alasan, waktu; tidak ada email lengkap"),

    G("W. Penjadwal harian dan email pengingat"),
    M(CRN, "Penjadwal menolak tanpa rahasia yang benar", "Di cmd: curl -i -X POST https://narative-api-ipl26.fly.dev/internal/daily ; lalu dengan header X-Cron-Secret: salah", "Keduanya 403 (atau 404 bila CRON_SECRET belum diatur di Fly)"),
    M(CRN, "Penjadwal berhasil dengan rahasia benar", "curl -i -X POST -H \"X-Cron-Secret: ISI_RAHASIA\" https://narative-api-ipl26.fly.dev/internal/daily", "200 dengan {\"reminders_sent\":N,\"payments_checked\":N,\"payments_paid\":N}; boleh diulang tanpa efek ganda"),
    M(CRN, "Penyapu menemukan pembayaran yang terlewat", "Bayar pesanan di simulator sandbox lalu panggil penjadwal sebelum status berubah (atau saat notifikasi gagal)", "payments_paid ≥ 1 dan paket berlaku", "Sulit dipancing; boleh ditandai tidak diuji bila notifikasi selalu sampai"),
    M(CRN, "Email pengingat langganan", "Buat paket akun uji tinggal ≤ 3 hari (minta bantuan menyiapkan perintah ubah tanggal), lalu panggil penjadwal", "Email 'Paket Middle NARAtive-mu berakhir N hari lagi' (atau 'besok', 'hari ini') masuk dengan tombol 'Lihat paket' tanpa harga; panggilan kedua tidak mengirim lagi", "Butuh mengubah tanggal berakhir akun uji lewat basis data"),
    M(CRN, "Cron eksternal terpasang", "Pasang pekerjaan harian di layanan cron eksternal lalu lihat riwayat jalan", "Pekerjaan berjalan sekali sehari dengan hasil 200"),

    G("X. Tampilan mobile (lebar 390 px) dan animasi"),
    M(MOB, "Beranda, Koleksi, dan hasil analisis di HP", "Buka DevTools Chrome (F12), ikon perangkat, pilih lebar 390 px; kunjungi tiap halaman", "Tidak ada gulir horizontal; kartu tersusun 2 kolom di Koleksi; teks terbaca; tombol mudah ditekan"),
    M(MOB, "Halaman Bayar, Berlangganan, dan invoice di HP", "Lebar 390 px: Berlangganan, Bayar, Invoice", "Kartu paket satu kolom; jendela pembayaran muat; tabel invoice bisa digeser ke samping tanpa merusak halaman"),
    M(MOB, "Mode baca dan sidebar di HP", "Lebar 390 px: buka buku, buka menu samping", "Menu samping terbuka sebagai panel (maksimal 85% lebar) dan bisa ditutup; teks bacaan nyaman"),
    M(MOB, "Admin di HP", "Lebar 390 px: /admin", "Kartu dan grafik satu kolom, tabel tidak keluar layar, kartu Kelola akun bisa dipakai"),
    M(MOB, "Pop-up besar di HP", "Lebar 390 px: buka dialog seri dan pop-up paket", "Dialog tidak lebih tinggi dari layar dan bisa digulir"),
    M(ANI, "Perpindahan halaman memudar halus", "Pindah antar Beranda, Koleksi, Berlangganan", "Halaman baru muncul dengan pudar singkat (sekitar 0,2 detik), tidak berkedip"),
    M(ANI, "Kartu muncul bertahap dan efek angkat", "Buka Koleksi dan Berlangganan; arahkan kursor ke kartu", "Kartu muncul naik satu per satu; kartu terangkat sedikit saat disorot; kartu tidak macet di posisi bergeser setelah animasi selesai"),
    M(ANI, "Hormati pengaturan kurangi gerak", "DevTools lalu Rendering lalu pilih 'prefers-reduced-motion: reduce'; muat ulang dan pindah halaman", "Tidak ada animasi pudar, muncul bertahap, atau efek angkat"),

    G("Y. Keamanan dasar dan keandalan"),
    M(SEC, "Data tiap akun terpisah", "Dengan dua akun, salin alamat e-book akun A ke akun B", "Akun B mendapat 'Dokumen tidak ditemukan' untuk semua halaman buku (hasil, baca, rangkuman, tokoh)"),
    M(SEC, "Halaman admin diblokir di server, bukan hanya disembunyikan", "Akun biasa buka https://narative-api-ipl26.fly.dev/admin/overview lewat alat (curl dengan token akunnya)", "403 'Fitur ini khusus admin.'"),
    M(SEC, "Penangguhan memutus sesi yang sedang berjalan", "Sudah dicakup kasus V; periksa bahwa tab yang sudah terbuka juga dikeluarkan pada tindakan berikutnya", "Tindakan berikutnya mengembalikan ke halaman masuk"),
    M(REL, "Analisis tetap berjalan saat tab ditutup", "Unggah e-book, tutup tab, buka lagi 2 menit kemudian", "E-book berstatus selesai atau masih berjalan dengan progres, bukan hilang"),
    M(REL, "Muat ulang saat analisis berjalan", "Muat ulang halaman hasil di tengah analisis", "Progres lanjut dari posisi terakhir"),
    M(REL, "Server baru bangun (cold start)", "Biarkan mesin api tidur lalu buka situs", "Sesaat mungkin 502 atau memuat lama (sekitar 10 detik), lalu pulih tanpa merusak data", "Hanya relevan bila Fly kembali ke mode hemat"),
]
