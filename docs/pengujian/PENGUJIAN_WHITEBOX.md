# Pengujian White Box NARAtive

Dokumen ini menjelaskan pengujian berdasarkan isi kode: seberapa banyak kode yang dijalankan tes (cakupan), seberapa rumit tiap fungsi (kompleksitas siklomatik), dan jalur-jalur logika (basis path) pada fungsi yang paling penting. Daftar kasus ujinya ada di berkas Excel `NARAtive_Test_Case.xlsx`, lembar **White Box** (ID WB001 dan seterusnya).

Hasil dijalankan pada **27 November 2026** (dua kali: 1.856 tes pada pagi hari, lalu 1.925 tes setelah dua berkas tes baru ditambahkan; angka di bawah memakai jalan terakhir) di laptop (bukan di Fly), memakai database uji SQLite sementara, LLM palsu, dan Midtrans palsu. Jadi tidak ada uang, kuota LLM, atau data web final yang tersentuh.

## 1. Ringkasan

| Hal | Hasil |
|---|---|
| Jumlah tes otomatis | 1.925 |
| Lulus | 1.925 |
| Gagal | 0 |
| Dilewati | 0 |
| Waktu jalan | sekitar 19 menit (1.163 detik) |
| Cakupan baris, seluruh kode `app/` | **89,6%** (5.306 dari 5.922 baris) |
| Cakupan baris, tanpa skrip alat pengembang dan `db_setup.py` | **95,7%** (5.240 dari 5.475 baris) |
| Jumlah blok kode yang dianalisis radon | 564 |
| Kompleksitas rata-rata | **4,30** (peringkat A, sederhana) |

Catatan penting tentang angka cakupan: 11 berkas di `app/tools/` dan `app/db/db_setup.py` (447 baris) adalah skrip yang dijalankan manual lewat terminal (misalnya `jadikan_admin`, `rescore`, `tokoh`), bukan bagian dari web. Berkas itu tidak punya tes sehingga cakupannya 0% dan menurunkan angka total. Kedua angka sengaja ditampilkan supaya jujur.

Dua berkas tes baru hasil temuan white box, `test_auth_boundaries.py` dan `test_document_title.py`, sudah dijalankan dan lulus semua (69 tes tambahan). Lihat bagian Temuan.

## 2. Cara menjalankan ulang

Di cmd, folder `backend`:

```
.venv\Scripts\python.exe -B -m pytest -q --cov=app --cov-report=term-missing --cov-report=json:coverage.json --cov-report=html:htmlcov --junitxml=hasil_pytest.xml
.venv\Scripts\python.exe -m radon cc app -s -a -nC
```

Lalu memperbarui Excel (jangan lakukan ini sesudah mulai mengisi hasil manual di Google Sheets):

```
.venv\Scripts\python.exe ..\docs\pengujian\susun_test_case.py
```

Laporan cakupan yang bisa dibuka di peramban: `backend\htmlcov\index.html`.

## 3. Cakupan kode

Yang diukur adalah **cakupan baris** (berapa baris kode yang pernah dijalankan oleh tes). Cakupan percabangan (`--cov-branch`) belum diukur, jadi angka di sini tidak boleh dibaca sebagai "semua cabang if sudah diuji".

| Paket | Baris | Tercakup | Persen |
|---|---|---|---|
| `app/api` (router dan skema) | 990 | 976 | 98,6% |
| `app/core` (keamanan, konfigurasi, paket) | 113 | 111 | 98,2% |
| `app/db` (model dan koneksi) | 240 | 240 | 100% |
| `app/extraction` (pembaca PDF, EPUB, OCR) | 1.562 | 1.457 | 93,3% |
| `app/ml` (aturan rating, kamus) | 45 | 45 | 100% |
| `app/services` (logika bisnis) | 2.482 | 2.385 | 96,1% |
| `app/main.py` | 43 | 26 | 60,5% |
| **Jumlah tanpa skrip alat** | **5.475** | **5.240** | **95,7%** |

### Modul yang cakupannya di bawah 90% (kode yang dijalankan di produksi)

| Modul | Persen | Penjelasan |
|---|---|---|
| `app/services/heaviness.py` | 52,5% | Fungsi `rate` dan `rate_document` yang meminta LLM menilai bobot cerita dari cuplikan tidak dijalankan langsung oleh tes (tes memakai LLM palsu di `llm_analyzer`). Fungsi ini dipanggil dari `jobs.py` dan alat `rate_heaviness`. Pemilihan cuplikan (`sample_text`) sudah tercakup. |
| `app/main.py` | 60,5% | Blok `lifespan` (yang berjalan saat server menyala: memulai antrean, memulihkan status menggantung) tidak dijalankan oleh tes karena `TestClient` tidak memicunya. Ini diuji manual saat server hidup (kasus keandalan di Black Box). |
| `app/services/jobs.py` | 75,9% | Yang belum tercakup adalah `_loop` dan `start_worker` (thread yang menunggu antrean dan memulihkan dokumen tertunda saat server menyala). Isi pemrosesan (`process`) sudah diuji. |
| `app/extraction/pdf_utils.py` | 79,9% | Parser PDF lama (`legacy`). Pembaca baru (`pdf_markdown`) 99,6%. Yang belum tercakup adalah cabang galat pada pemisahan kata yang menempel dan perbaikan huruf awal bab (drop cap) yang butuh contoh PDF khusus. |
| `app/services/reader_jobs.py` | 88,0% | Yang belum tercakup adalah `_loop` dan `start_worker` (thread pembaca). Pembacaan (`process_read`) dan pemulihan setelah server mati sudah diuji. |
| `app/core/security.py` | 96,3% (naik dari 88,9%) | Cabang token kedaluwarsa dan tidak valid (baris 48 sampai 51) **kini tercakup** oleh `test_auth_boundaries.py`. Yang tersisa hanya cabang hash kata sandi rusak di `verify_password` (baris 26 dan 27). Modul ini keluar dari daftar di bawah 90%. |

Modul seperti `billing.py` (98,4%), `characters.py` (99,4%), `admin_stats.py`, `account_admin.py`, dan semua router (`admin`, `auth`, `billing`, `internal`, dan seterusnya) berada di 98% sampai 100%.

## 4. Kompleksitas siklomatik (radon)

Kompleksitas siklomatik (V(G)) menghitung jumlah jalur logika independen dalam satu fungsi. Rumusnya: **V(G) = jumlah titik keputusan + 1** (tiap `if`, `for`, `while`, `except`, `and`, `or`, dan perulangan dalam ekspresi dihitung).

| Peringkat | Rentang V(G) | Arti | Jumlah blok |
|---|---|---|---|
| A | 1 sampai 5 | sederhana | 442 |
| B | 6 sampai 10 | cukup sederhana | 75 |
| C | 11 sampai 20 | agak kompleks | 33 |
| D | 21 sampai 30 | kompleks | 5 |
| E | 31 sampai 40 | sangat kompleks | 5 |
| F | di atas 40 | sangat sulit diuji | 4 |
| | | **Total** | **564** |

Rata-rata **4,30** (peringkat A). 517 dari 564 blok (92%) berada di peringkat A atau B.

### Fungsi dengan kompleksitas tertinggi

| V(G) | Fungsi | Berkas | Keterangan |
|---|---|---|---|
| 57 | `run` | `services/summarizer.py` | Alur pembuatan rangkuman bertingkat (kelompok bab, ulang, cadangan lokal). Diuji lewat 32 tes pipeline. |
| 54 | `overview` | `services/admin_stats.py` | Menyusun semua angka dasbor admin. Cakupan 100%; kompleksitas tinggi karena banyak agregat. |
| 52 | `main` | `tools/inspect_dropcaps.py` | Alat pengembang, bukan bagian web. |
| 42 | `split_chapters` | `extraction/pdf_utils.py` | Pemotongan bab dari PDF lama (22 tes). |
| 40 | `build` | `services/characters.py` | Penyusunan tokoh (kandidat, hitung sebutan, saringan). |
| 35 | `read_epub` | `extraction/epub_utils.py` | Pembaca EPUB lama. |
| 33 | `_relations` | `services/characters.py` | Pemetaan relasi tokoh. |
| 33 | `read_epub_markdown` | `extraction/epub_markdown.py` | Pembaca EPUB Markdown. |
| 32 | `prepare_pdf` | `extraction/ocr.py` | Persiapan PDF dengan Tesseract dan 9router vision. |
| 30 | `_generate_gemini` | `services/summarizer.py` | Panggilan Gemini dengan penanganan kuota dan coba ulang. |

Catatan: fungsi yang kompleks bukan berarti salah, tetapi lebih sulit diuji sampai tuntas. Modul-modul di atas punya cakupan tinggi (misalnya `characters.py` 99,4%, `admin_stats.py` 100%, `summarizer.py` 94,4%), tetapi cakupan baris tidak membuktikan semua kombinasi cabangnya teruji. Usulan memecahnya menjadi fungsi-fungsi kecil dicatat sebagai perbaikan lanjutan dan tidak dikerjakan sekarang agar kode yang sudah stabil tidak berubah menjelang presentasi.

Fungsi yang baru ditulis pada R37 sampai R39 semuanya sederhana: `reminders.send_due` 3, `account_admin.suspend` 3, `account_admin.reactivate` 2, `account_admin.mask_email` 4, `internal.daily` 4, `billing.sweep` 3.

## 5. Basis path pada fungsi penting

Basis path testing: dari diagram alir sebuah fungsi dihitung V(G), lalu dibuat himpunan jalur independen sebanyak V(G) yang masing-masing menempuh minimal satu cabang baru. Jumlah jalur ini adalah batas bawah banyaknya tes yang diperlukan.

Hubungan dengan Excel: setiap jalur di bawah punya satu baris pada lembar White Box dengan nama fungsi dan nomor jalur yang sama.

### 5.1 `billing.ensure_can_upload` (cek batas sebelum unggah), V(G) = 7

Titik keputusan: 3 `if` dan 3 `and` di dalamnya (jadi 6), maka V(G) = 6 + 1 = 7.

```mermaid
flowchart TD
    A([mulai]) --> B{batas halaman ada\ndan halaman melebihi?}
    B -- ya --> X1[402 batas halaman]
    B -- tidak --> C{batas e-book ada\ndan e-book aktif penuh?}
    C -- ya --> X2[402 koleksi penuh]
    C -- tidak --> D{kuota bulanan ada dan\nsisa kuota tidak cukup?}
    D -- ya --> X3[402 kuota habis + tanggal reset]
    D -- tidak --> E([diizinkan])
```

| Jalur | Kondisi | Hasil | Tes (ID di Excel) |
|---|---|---|---|
| 1 | tidak ada batas apa pun (High) | diizinkan | WB019 |
| 2 | batas halaman ada, halaman di bawah atau sama dengan batas (50 dari 50) | lanjut ke pemeriksaan berikutnya | WB015 |
| 3 | halaman melebihi batas (51 dari 50) | 402 | WB014 (dan WB016 untuk Middle) |
| 4 | batas e-book ada, belum penuh | lanjut | WB015 dan WB021 |
| 5 | e-book aktif sudah di batas (3 dari 3) | 402 | WB017 |
| 6 | kuota bulanan masih cukup | diizinkan | WB015 |
| 7 | sisa kuota ≤ jumlah e-book yang sedang dibaca | 402 | WB018 dan WB020 |

### 5.2 `billing.settle` (pembayaran dinyatakan lunas), V(G) = 8

Titik keputusan: `if paid`, `if gateway`, `or` (metode dari gateway atau lama), `if upgrade`, dua `and` pada penentuan "paket masih aktif", dan satu ekspresi kondisi `start = ... if active else now`. Jadi 7 titik, maka V(G) = 8.

```mermaid
flowchart TD
    A([mulai]) --> B{sudah paid?}
    B -- ya --> Z([selesai, tidak ada efek])
    B -- tidak --> C[status paid dan waktu bayar]
    C --> D{ada data gateway?}
    D -- ya --> E[ambil label metode, atau pakai yang lama]
    D -- tidak --> F
    E --> F[catat kejadian]
    F --> G{jenis upgrade?}
    G -- tidak --> H[tambah analisis tambahan]
    G -- ya --> I{paket berbayar\ndan ada tanggal berakhir\ndan masih di masa depan?}
    I -- ya --> J[mulai dari tanggal berakhir lama]
    I -- tidak --> K[mulai dari sekarang]
    J --> L[+30 hari]
    K --> L
    H --> M[simpan lalu kirim invoice]
    L --> M
```

| Jalur | Kondisi | Hasil | Tes (ID di Excel) |
|---|---|---|---|
| 1 | pesanan sudah paid | berhenti, tidak ada perubahan (aman dipanggil dua kali) | WB027 |
| 2 | upgrade, pengguna Standard | 30 hari dari sekarang | WB028 |
| 3 | upgrade, paket berbayar tanpa tanggal berakhir | 30 hari dari sekarang | belum ada tes khusus (kondisi ini hanya muncul pada data pengembangan) |
| 4 | upgrade, paket aktif | 30 hari dari tanggal berakhir lama | WB029, WB030, WB031 |
| 5 | pay_per_check | analisis tambahan bertambah, tier tetap | WB032 |
| 6 | ada data gateway dengan jenis dikenal | metode tersimpan sebagai label | WB033 |
| 7 | ada data gateway tanpa jenis dikenal | metode lama dipertahankan | tercakup tidak langsung lewat WB033 |
| 8 | (tak terjangkau) paket berbayar, tanggal berakhir ≤ sekarang | | tidak mungkin terjadi, lihat temuan di bawah |

**Temuan:** jalur 8 tidak mungkin terjadi. Properti `paid_tier` sudah mengembalikan `free` untuk paket yang tanggalnya lewat, sehingga syarat pertama (`paid_tier != "free"`) sudah salah sebelum syarat ketiga diperiksa. Pemeriksaan `tier_expires_at > now` di dalam `settle` jadi berlebih (tidak berbahaya). Jadi jalur efektif ada 7; satu di antaranya (jalur 3) belum punya tes khusus dan satu (jalur 7) hanya tercakup tidak langsung.

### 5.3 `doc_type.classify` (apakah dokumen sebuah cerita), V(G) = 7

Titik keputusan: `if` awal, dua `or`, `if timeout is None`, `if not result`, dan ekspresi generator `any(...)`. V(G) = 6 + 1 = 7.

```mermaid
flowchart TD
    A([mulai]) --> B{pemeriksaan mati,\natau AI belum diatur,\natau tidak ada teks?}
    B -- ya --> N1([novel])
    B -- tidak --> C[susun cuplikan]
    C --> D{tanpa batas waktu?}
    D -- ya --> E[panggil LLM dan tunggu]
    E --> R([hasil LLM])
    D -- tidak --> F[panggil di thread, tunggu paling lama N detik]
    F --> G{ada jawaban?}
    G -- ya --> R
    G -- tidak --> N2([novel, peringatan dicatat])
```

| Jalur | Kondisi | Hasil | Tes (ID di Excel) |
|---|---|---|---|
| 1 | pemeriksaan dimatikan | novel tanpa panggilan LLM | WB098 |
| 2 | AI belum dikonfigurasi | novel tanpa panggilan | WB098 |
| 3 | tidak ada teks (daftar kosong atau spasi) | novel tanpa panggilan | WB098 |
| 4 | tanpa batas waktu, jawaban "bukan_cerita" | other | WB099 |
| 5 | tanpa batas waktu, jawaban cerita, error, atau tak terbaca | novel | WB099, WB100 |
| 6 | dengan batas waktu, jawaban datang tepat waktu | sesuai jawaban | WB101 |
| 7 | dengan batas waktu, jawaban terlambat | novel dan peringatan | WB101 |

### 5.4 `security.get_current_user` (membaca token), V(G) = 6

Titik keputusan: `if credentials is None`, dua klausa `except`, `if user is None`, dan `or not user.is_active`. V(G) = 5 + 1 = 6.

| Jalur | Kondisi | Hasil | Tes (ID di Excel) |
|---|---|---|---|
| 1 | tanpa token | 401 "Silakan masuk terlebih dahulu." | WB088 |
| 2 | token kedaluwarsa | 401 "Sesi berakhir. Silakan masuk lagi." | WB089 |
| 3 | token rusak, kunci lain, atau tanpa isi `sub` yang valid | 401 "Sesi tidak valid. Silakan masuk lagi." | WB090 |
| 4 | akun tidak ada | 401 "Akun tidak ditemukan atau tidak aktif." | WB091 |
| 5 | akun ditangguhkan atau terhapus | 401 pesan yang sama | WB091 |
| 6 | token sah, akun aktif | lanjut dengan data akun | WB092 |

Sebelum `test_auth_boundaries.py` ditulis, jalur 2, 3, dan 4 belum punya tes yang memeriksa pesannya (jalur 1 dan 5 sudah tercakup tes lain). Keenam jalur kini punya tes dan semuanya lulus (WB088 sampai WB092).

### 5.5 `analyzer.rate` (penentuan rating), V(G) menurut radon = 6

Fungsi memeriksa aturan Explicit, Mature, Teen berurutan dan jatuh ke General bila tidak ada yang terpenuhi. Setiap aturan butuh dua syarat sekaligus (persen dan jumlah paragraf). Delapan jalur diuji (WB001 sampai WB008): Explicit; Explicit tidak terpenuhi karena paragraf kurang; Mature lewat kekerasan; Mature lewat seksual; Mature lewat keduanya; Teen lewat kekerasan; Teen lewat seksual; General. Ditambah sepuluh pasangan nilai batas (WB009: 2,9 dan 3,0; 14,9 dan 15,0; 0,4 dan 0,5; dan seterusnya). Jumlah jalur yang diuji (8) lebih banyak dari batas bawah V(G) = 6.

## 6. Temuan dan tindak lanjut

| # | Temuan | Tindakan |
|---|---|---|
| 1 | **UC-19 (ubah judul) tidak punya tes backend sama sekali.** | Ditulis `backend/tests/test_document_title.py` (nilai batas 1, 254, 255, 256 karakter, spasi saja, akses orang lain, daftar, hapus). |
| 2 | Cabang token kedaluwarsa dan tidak valid di `security.py` tidak diuji; pesan login gagal tidak dicek isinya; batas nama dan kata sandi saat pendaftaran hanya diuji sebagian. | Ditulis `backend/tests/test_auth_boundaries.py`. |
| 3 | Jalur `settle` untuk paket berbayar yang kedaluwarsa tidak terjangkau (pemeriksaan berlebih). | Dicatat; tidak berbahaya, tidak diubah. |
| 4 | Blok `lifespan` di `main.py` (60,5%) tidak tercakup tes otomatis. | Diuji manual saat server hidup (lihat kasus keandalan, Black Box). |
| 5 | Cakupan percabangan belum diukur. | Usulan: jalankan `pytest --cov --cov-branch` sebagai lanjutan. |
| 6 | Fungsi `summarizer.run` (57) dan `admin_stats.overview` (54) sangat kompleks. | Diuji luas lewat tes integrasi; perombakan dicatat sebagai perbaikan lanjutan. |

Semua tes tambahan di atas sudah dijalankan dan lulus; hasilnya sudah terisi di lembar White Box dan Black Box pada Excel.
