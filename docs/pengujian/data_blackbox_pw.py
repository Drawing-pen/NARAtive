from kasus import G


def P(fitur, skenario, input_, expected, judul, catatan=""):
    return {
        "fitur": fitur, "skenario": skenario, "input": input_, "expected": expected,
        "metode": "Playwright", "tes": (), "pw": judul, "env": None, "catatan": catatan,
    }


BLACKBOX_PW = [
    G("AO. Alur otomatis di lokal (Playwright, Chromium, backend uji dengan LLM tiruan dan pembayaran simulasi)"),
    P("Halaman publik", "Backend hidup", "GET /health", "{\"status\":\"ok\"}", "backend hidup"),
    P("Halaman publik", "Beranda terbuka untuk tamu", "Buka /", "Tautan Masuk dan Berlangganan tampil", "beranda terbuka untuk tamu dengan tombol Masuk"),
    P("Halaman publik", "Kebijakan privasi terbuka dari footer tanpa login", "Klik 'Kebijakan privasi' di footer", "Halaman terbuka dengan 5 bagian dan tanpa kata OCR atau scan", "kebijakan privasi terbuka dari footer tanpa login dan memuat lima bagian"),
    P("Halaman publik", "Berlangganan untuk tamu: tiga paket tanpa harga, ajakan masuk", "Buka /berlangganan tanpa login", "Standard, Middle, High tampil, 'Masuk untuk memilih paket', tidak ada harga", "halaman Berlangganan untuk tamu menampilkan tiga paket tanpa harga dan mengajak masuk"),
    P("Halaman publik", "Berlangganan setelah masuk menampilkan harga", "Masuk lalu buka /berlangganan", "Harga 29.000 dan 59.000 tampil", "setelah masuk, halaman Berlangganan menampilkan harga paket"),
    P("Halaman publik", "Halaman yang tidak ada", "Buka /halaman-ngawur", "Pesan 'tidak ditemukan'", "halaman yang tidak ada menampilkan pesan tidak ditemukan"),
    P("Halaman publik", "Halaman terlindungi memaksa masuk dengan alamat tujuan", "Buka /koleksi, /profil, /admin tanpa login", "Dialihkan ke /masuk?next=...", "halaman terlindungi memaksa masuk dan membawa alamat tujuan"),

    P("Daftar dan masuk", "Daftar dengan kode dari email lalu masuk ke Koleksi kosong", "Isi form daftar, ambil kode 6 angka dari email, verifikasi", "Diarahkan ke Koleksi dengan ajakan unggah e-book pertama", "daftar dengan kode dari email lalu masuk ke Koleksi kosong"),
    P("Daftar dan masuk", "Kode verifikasi salah", "Kode selain yang dikirim", "Pesan 'Kode verifikasi salah.' dan tetap di halaman daftar", "kode verifikasi salah ditolak dengan pesan"),
    P("Daftar dan masuk", "Email yang sudah terdaftar ditolak", "Daftar memakai email akun yang ada", "Pesan 'Email sudah terdaftar. Silakan masuk.'", "email yang sudah terdaftar ditolak"),
    P("Daftar dan masuk", "Isian tidak valid tidak mengirim kode", "Kata sandi 7 karakter", "Peringatan tampil dan layar kode tidak muncul", "isian tidak valid ditolak sebelum dikirim"),
    P("Daftar dan masuk", "Masuk gagal memakai pesan yang sama untuk sandi salah dan email tak dikenal", "Sandi salah; email tidak terdaftar", "'Email atau kata sandi salah.' pada keduanya", "masuk dengan sandi salah memakai pesan umum"),
    P("Daftar dan masuk", "Masuk berhasil, halaman masuk dialihkan saat sudah login, lalu keluar", "Masuk, buka /masuk, klik Keluar, buka /koleksi", "Koleksi; /masuk dialihkan ke Koleksi; setelah keluar /koleksi meminta masuk", "masuk berhasil, halaman masuk dialihkan saat sudah login, lalu keluar"),
    P("Daftar dan masuk", "Sesi yang dihapus mengembalikan ke halaman masuk", "Hapus localStorage lalu buka /koleksi", "Dialihkan ke /masuk", "sesi yang dihapus mengembalikan ke halaman masuk"),
    P("Daftar dan masuk", "Lupa kata sandi: kode lewat email lalu sandi baru berlaku", "Kirim kode, isi kode dan sandi baru, lalu masuk dengan sandi lama dan baru", "Sandi lama ditolak, sandi baru berhasil", "lupa kata sandi: kode lewat email lalu sandi baru berlaku"),

    P("Unggah dan hasil", "EPUB novel dianalisis lalu hasilnya Mature, rincian terkunci untuk Standard", "novel.epub (2 paragraf seksual dan 1 kekerasan dari 12), akun Standard", "Status 'Selesai dianalisis', rating Mature, kartu rincian terkunci, tanpa batang dimensi", "EPUB novel dianalisis lalu hasilnya Mature, rincian terkunci untuk Standard"),
    P("Unggah dan hasil", "Rincian rating terbuka untuk Middle", "Akun Middle mengunggah novel.epub", "Tiga batang dimensi tampil", "pengguna Middle melihat rincian rating per dimensi"),
    P("Mode baca", "Safe Mode menyamarkan paragraf seksual, ketuk membuka, ganti bab menyamarkan ulang", "Mode baca bab 2 dengan Safe Mode aktif", "2 paragraf disamarkan; ketuk membuka satu; 'Samarkan lagi' menutup; Safe Mode dimatikan menampilkan semua", "Safe Mode menyamarkan paragraf seksual, ketuk membuka, ganti bab menyamarkan ulang"),
    P("Unggah dan hasil", "Ubah judul: berhasil, kosong ditolak, batal memakai judul lama", "Judul 'Judul Baru Uji', lalu spasi saja, lalu Batal", "Judul berubah; kosong tidak tersimpan; batal mempertahankan judul", "ubah judul: berhasil, lalu kosong ditolak dan batal memakai judul lama"),
    P("Rangkuman dan tokoh", "Rangkuman, tokoh, dan relasi terkunci untuk Standard", "Akun Standard membuka tiga halaman itu", "Halaman terkunci dan menyebut paket Middle", "rangkuman dan tokoh terkunci untuk Standard"),
    P("Unggah dan hasil", "Dokumen bukan novel diberi status Bukan novel", "artikel.epub", "Status 'Bukan novel' tampil di kartu", "dokumen bukan novel diberi status Bukan novel dan menu terkunci"),
    P("Unggah dan hasil", "Format tidak didukung ditolak", "catatan.txt", "Pesan 'Format file tidak didukung. Unggah file berformat PDF atau EPUB.'", "format tidak didukung ditolak dengan pesan"),
    P("Unggah dan hasil", "Nilai batas halaman: PDF 51 halaman ditolak untuk Standard", "panjang.pdf (51 halaman)", "Pesan 'Batas halaman tercapai' dan 'maksimal 50 halaman'", "PDF 51 halaman melewati batas halaman Standard dan ditolak"),
    P("Unggah dan hasil", "Hapus e-book: batal tidak menghapus, konfirmasi menghapus", "Hapus, Batal, lalu Hapus dan 'Ya, hapus'", "Batal mempertahankan; konfirmasi menghapus dan Koleksi kembali kosong", "hapus e-book: batal tidak menghapus, konfirmasi menghapus"),
    P("Unggah dan hasil", "E-book milik orang lain tidak bisa dibuka", "Akun lain membuka /buku/ID", "Tampil 'Dokumen tidak ditemukan'", "e-book milik orang lain tidak bisa dibuka"),

    P("Pembayaran", "Beli Middle: bayar simulasi, status berhasil, invoice, dan email invoice", "/bayar?paket=middle lalu 'Simulasikan pembayaran berhasil'", "Pesanan paid Rp29.000, tier middle, halaman invoice memuat nomor pesanan, email invoice terkirim", "beli Middle: bayar simulasi, status berhasil, invoice, dan email invoice"),
    P("Pembayaran", "Membuka pembelian yang sama dua kali memakai pesanan yang sama", "/bayar?paket=high dua kali", "Hanya satu pesanan di riwayat", "membuka pembelian yang sama dua kali memakai pesanan yang sama"),
    P("Pembayaran", "Nilai batas jumlah analisis tambahan: 0 dan 11 ditolak, 1 dan 10 diterima", "checkout pay_per_check jumlah 0, 11, 1, 10", "422, 422, 201 (Rp5.000), 201 (Rp50.000)", "nilai batas jumlah analisis tambahan: 0 dan 11 ditolak, 1 dan 10 diterima"),
    P("Pembayaran", "Aturan paket: High tidak membeli analisis tambahan", "High checkout pay_per_check", "400 'Paket High tanpa batas analisis, tidak perlu membeli analisis tambahan.'", "aturan paket: High tidak beli analisis tambahan dan tidak boleh turun paket"),
    P("Pembayaran", "Invoice yang tidak ada tidak bisa dilihat", "/invoice/NAR-0-tidakada", "Pesan tidak ditemukan atau tidak tersedia", "invoice milik akun lain tidak bisa dilihat"),

    P("Admin", "Pengguna biasa dialihkan dari /admin dan tidak melihat tautan Admin", "Akun Standard", "Tautan Admin tidak ada, /admin dialihkan", "pengguna biasa dialihkan dari /admin dan tidak melihat tautan Admin"),
    P("Admin", "Dasbor tanpa data pribadi dan filter periode berfungsi", "Admin membuka /admin, memilih tahun, bulan, lalu kembali ke 30 hari", "Judul 'Pantauan sistem', kartu tampil, tanpa email pengguna, label periode berubah", "dasbor tampil tanpa data pribadi dan filter periode berfungsi"),
    P("Admin", "Kelola akun: cari, tangguhkan, tidak bisa masuk, aktifkan kembali, log tercatat", "Cari sebagian dan penuh, alasan 4 dan 5 karakter, tangguhkan, masuk, aktifkan", "Sebagian: 'Akun tidak ditemukan.'; hasil tersamarkan; tombol nonaktif untuk 4 karakter; email penangguhan memuat alasan; masuk ditolak 'Akun ditangguhkan...'; aktif kembali berhasil; log 2 baris tanpa email lengkap", "kelola akun: cari tersamarkan, tangguhkan, tidak bisa masuk, aktifkan kembali, log tercatat"),
    P("Admin", "Akun admin tidak bisa ditangguhkan", "Cari email admin", "'Akun admin tidak bisa ditangguhkan.' tanpa tombol", "akun admin tidak bisa ditangguhkan"),
    P("Admin", "Endpoint admin ditolak di server untuk pengguna biasa", "GET /admin/overview dengan token Standard", "403", "endpoint admin ditolak di server untuk pengguna biasa"),
    P("Penjadwal", "Tanpa rahasia atau rahasia salah ditolak, rahasia benar menjawab angka", "POST /internal/daily", "403, 403, 200 dengan tiga angka", "tanpa rahasia atau rahasia salah ditolak, rahasia benar menjawab angka"),
    P("Penjadwal", "Metode GET tidak diizinkan", "GET /internal/daily", "405", "GET tidak diizinkan"),

    P("Mobile 390 px", "Halaman publik tidak bergulir ke samping", "/, /masuk, /daftar, /lupa-sandi, /berlangganan, /kebijakan-privasi", "Lebar konten tidak melebihi layar", "halaman publik tidak bergulir ke samping"),
    P("Mobile 390 px", "Koleksi, profil, hasil, dan mode baca tidak bergulir ke samping", "Setelah masuk dan unggah novel", "Lebar konten tidak melebihi layar", "halaman setelah masuk, hasil analisis, dan mode baca tidak bergulir ke samping"),
    P("Mobile 390 px", "Halaman bayar tidak bergulir ke samping", "/bayar?paket=middle", "Lebar konten tidak melebihi layar", "halaman bayar dan invoice tidak bergulir ke samping"),
    P("Mobile 390 px", "Dasbor admin tidak bergulir ke samping", "/admin", "Lebar konten tidak melebihi layar", "dasbor admin tidak bergulir ke samping"),
    P("Animasi", "Kartu paket memakai animasi muncul bertahap", "/berlangganan", "animation-name reveal-up", "kartu paket memakai animasi muncul bertahap"),
    P("Animasi", "Kartu paket tetap bisa terangkat saat disorot setelah animasi selesai", "Kursor di atas kartu", "transform tidak 'none'", "kartu paket tetap bisa terangkat saat disorot setelah animasi selesai"),
    P("Animasi", "Pengaturan kurangi gerak mematikan animasi", "Emulasi prefers-reduced-motion: reduce", "animation-name none dan tanpa efek angkat", "pengaturan kurangi gerak mematikan animasi"),
    P("Animasi", "Perpindahan halaman tidak membuat halaman kosong", "Klik Berlangganan dari beranda", "Halaman tujuan tampil penuh", "perpindahan halaman tidak membuat halaman kosong"),
]
