from kasus import C, G

R = "rating (analyzer.rate), V(G) 6"
Q = "kuota (billing.ensure_can_upload), V(G) 7"
CQ = "kuota (billing.consume_analysis), V(G) 4"
ST = "pembayaran (billing.settle), V(G) 8"
RF = "pembayaran (billing.refresh/_reconcile), V(G) 7"
SW = "penyapu (billing.sweep), V(G) 3"
WH = "webhook (midtrans_notification), V(G) 11"
CO = "checkout (billing.checkout), V(G) 13"
RM = "pengingat (reminders.send_due), V(G) 3"
CR = "cron (internal.daily), V(G) 4"
SU = "tangguhkan (account_admin.suspend), V(G) 3"
RE = "aktifkan (account_admin.reactivate), V(G) 2"
MK = "penyamaran (mask_email, mask_name), V(G) 4 dan 2"
DA = "hapus akun (accounts.delete_account), V(G) 5"
CL = "jenis dokumen (doc_type.classify), V(G) 7"
SE = "keamanan (security.get_current_user), V(G) 6"
LO = "login (auth.login), V(G) 4"
UP = "unggah (documents.upload_document), V(G) 21"
OV = "statistik admin (admin_stats.overview), V(G) 54"

WHITEBOX = [
    G("1. Aturan rating (jalur fungsi rate dan explain)"),
    C(R, "Jalur 1: seksual mencapai 3% dan paling sedikit 3 paragraf", "pct seksual 3,0; paragraf seksual 3", "Rating Explicit (usia 21+)", tes=["test_rating_breakdown.TestExplain::explicit"]),
    C(R, "Jalur 2: seksual 3% tetapi hanya 2 paragraf (persen terpenuhi, jumlah paragraf kurang)", "pct seksual 3,0; paragraf seksual 2", "Tidak Explicit; turun ke aturan di bawahnya", tes=["test_rating_breakdown.TestExplain::a_percentage_without_enough_paragraphs"]),
    C(R, "Jalur 3: Mature karena kekerasan 30% dan 3 paragraf", "pct kekerasan 30,0; paragraf 3", "Rating Mature (17+), alasan menyebut kekerasan", tes=["test_rating_breakdown.TestExplain::mature_by_violence"]),
    C(R, "Jalur 4: Mature karena seksual 1% dan 2 paragraf", "pct seksual 1,0; paragraf 2", "Rating Mature (17+), alasan menyebut konten seksual", tes=["test_rating_breakdown.TestExplain::mature_by_sexual"]),
    C(R, "Jalur 5: Mature karena kekerasan dan seksual sekaligus", "kekerasan 30%/3 dan seksual 1%/2", "Rating Mature, alasan mencantumkan kedua dimensi", tes=["test_rating_breakdown.TestExplain::mature_by_both"]),
    C(R, "Jalur 6: Teen karena kekerasan 3% dan 2 paragraf", "pct kekerasan 3,0; paragraf 2", "Rating Teen (13+)", tes=["test_rating_breakdown.TestExplain::teen_by_violence"]),
    C(R, "Jalur 7: Teen karena seksual 0,5% dan 2 paragraf (ambang desimal)", "pct seksual 0,5; paragraf 2", "Rating Teen (13+)", tes=["test_rating_breakdown.TestExplain::teen_by_sexual"]),
    C(R, "Jalur 8: tidak ada aturan terpenuhi", "semua persen di bawah ambang", "Rating General (semua umur), alasan menyebut angka sebenarnya", tes=["test_rating_breakdown.TestExplain::general_says", "test_rating_breakdown.TestExplain::a_clean_book"]),
    C(R, "Nilai batas di sekitar ambang (2,9% dan 3,0%; 29,9% dan 30,0%; 0,4% dan 0,5%; 2,9% dan 3,0% kekerasan)", "10 pasangan persen dan jumlah paragraf", "Alasan selalu menyebut tingkat yang sama dengan hasil fungsi rate", tes=["test_rating_breakdown.TestExplain::the_reason_always_names"]),
    C(R, "Bahasa kasar tidak ikut menentukan rating", "pct bahasa kasar tinggi, seksual dan kekerasan nol", "Rating General dan tidak ada alasan tentang bahasa kasar", tes=["test_rating_breakdown.TestExplain::profanity_never_appears"]),
    C("ringkasan analisis (analyzer.summarize), V(G) 11", "Bobot cerita dari LLM dipakai apa adanya", "hasil LLM heaviness 42", "heaviness = 42, tanpa emosi", tes=["test_llm_analyzer.TestSummarizeWithoutEmotion::the_llm_heaviness_is_used_as_is", "test_llm_analyzer.TestSummarizeWithoutEmotion::no_emotion_is_reported"]),
    C("ringkasan analisis (analyzer.summarize), V(G) 11", "Tanpa bobot dari LLM, bobot jatuh ke persentase kekerasan", "heaviness LLM kosong", "heaviness = persen paragraf kekerasan", tes=["test_llm_analyzer.TestSummarizeWithoutEmotion::without_the_llm"]),
    C("ringkasan analisis (analyzer.summarize), V(G) 11", "Rating tetap memakai ambang per paragraf", "skor paragraf di sekitar ambang 0,5 dan 0,8", "Paragraf dihitung terdeteksi bila skor ≥ ambang", tes=["test_llm_analyzer.TestSummarizeWithoutEmotion::rating_still_uses_the_thresholds", "test_rating_breakdown.TestEndpoint::thresholds_are_reported_and_inclusive"]),

    G("2. Batas unggah dan kuota (ensure_can_upload, consume_analysis)"),
    C(Q, "Jalur 1: halaman melebihi batas paket (Standard 51 halaman)", "Standard, PDF 51 halaman", "Ditolak 402, pesan berisi batas halaman", tes=["test_upload_endpoint.TestQuota::cannot_upload_more_than_fifty_pages"]),
    C(Q, "Jalur 2: halaman tepat di batas (Standard 50 halaman)", "Standard, PDF 50 halaman", "Diterima", tes=["test_upload_endpoint.TestQuota::fifty_pages_are_allowed"]),
    C(Q, "Batas halaman Middle", "Middle, 300 dan 301 halaman", "300 diterima, 301 ditolak 402", tes=["test_upload_limits::middle_page_limit_is_300"]),
    C(Q, "Jalur 3: koleksi aktif penuh (Standard 3 e-book)", "Standard sudah punya 3 e-book", "Ditolak 402, pesan koleksi aktif penuh", tes=["test_upload_endpoint.TestQuota::full_library", "test_upload_limits::standard_active_book_limit_is_3"]),
    C(Q, "Jalur 4: kuota bulanan habis, pesan memuat tanggal reset", "Standard sudah memakai 3 analisis bulan ini", "Ditolak 402, ada tanggal 1 bulan depan", tes=["test_upload_endpoint.TestQuota::the_monthly_quota_blocks", "test_billing.TestQuotaCalendar::the_reset_date_is_named"]),
    C(Q, "Jalur 5: tier High tanpa batas (semua pemeriksaan dilewati)", "High, PDF sangat panjang dan banyak e-book", "Diterima", tes=["test_upload_limits::high_has_no_limits"]),
    C(Q, "Jalur 6: e-book yang sedang dibaca menahan kuota", "sisa kuota 1, sudah ada 1 e-book berstatus reading", "Unggahan berikutnya ditolak", tes=["test_pdf_reading.TestQuotaAndCapacity"]),
    C(Q, "Jalur 7: paket berbayar kedaluwarsa memakai batas Standard", "Middle sudah lewat masa berlaku", "Batas Standard berlaku", tes=["test_upload_limits::expired_middle_gets_standard_limits"]),
    C(Q, "E-book gagal dan 'bukan novel' tidak dihitung sebagai e-book aktif", "e-book berstatus failed atau not_novel", "Jumlah aktif tidak bertambah", tes=["test_not_novel.TestActiveBooks"]),
    C(CQ, "Jalur 1: kuota bulanan masih ada, dipakai dulu", "Standard, used 0 dari 3, extra_checks 2", "used menjadi 1, extra_checks tetap 2", tes=["test_upload_limits::monthly_quota_is_used_before_extra_checks", "test_upload_endpoint.TestQuota::an_upload_uses_one_analysis"]),
    C(CQ, "Jalur 2: kuota penuh, analisis tambahan dipakai", "Standard, used 3 dari 3, extra_checks 2", "extra_checks menjadi 1, used tetap 3", tes=["test_upload_limits::extra_checks_are_consumed_when_quota_is_full", "test_upload_endpoint.TestQuota::extra_analyses_are_used_after"]),
    C(CQ, "Jalur 3: periode bulan baru membuat baris kuota baru", "bulan berganti", "hitungan mulai dari 0, reset tiap tanggal 1 termasuk pergantian tahun", tes=["test_billing.TestQuotaCalendar"]),
    C(CQ, "Jalur 4: tier tanpa batas bulanan", "High", "Tidak ada pengurangan analisis tambahan", tes=["test_upload_limits::high_has_no_limits"]),

    G("3. Penyelesaian pembayaran (settle)"),
    C(ST, "Jalur 1: pesanan sudah berstatus paid, dipanggil lagi", "settle dua kali untuk pesanan yang sama", "Hasil hanya diterapkan sekali, invoice terkirim sekali", tes=["test_billing.TestPaying::settling_twice", "test_billing.TestPaying::a_paid_order_cannot_be_paid_again"]),
    C(ST, "Jalur 2: beli paket saat belum berlangganan", "Standard membeli Middle", "Tier middle, berlaku 30 hari dari sekarang", tes=["test_billing.TestPaying::paying_an_upgrade_activates"]),
    C(ST, "Jalur 3: perpanjang paket yang masih aktif", "Middle aktif sisa 10 hari membeli Middle lagi", "Berakhir 30 hari setelah tanggal berakhir lama (sisa hari tidak hangus)", tes=["test_billing.TestPaying::renewing_while_active"]),
    C(ST, "Jalur 4: perpanjang setelah paket berakhir", "Middle sudah lewat masa berlaku", "30 hari dihitung dari sekarang", tes=["test_billing.TestPaying::renewing_after_it_ended"]),
    C(ST, "Jalur 5: naik paket saat paket lama masih aktif", "Middle aktif membeli High", "Sisa hari terbawa, tier menjadi high", tes=["test_billing.TestPaying::upgrading_to_a_higher_plan", "test_billing.TestPaying::upgrading_after_the_old_plan_ended"]),
    C(ST, "Jalur 6: beli analisis tambahan", "pay_per_check, jumlah 3", "extra_checks bertambah 3, tier tidak berubah", tes=["test_billing.TestPaying::paying_for_extra_analyses"]),
    C(ST, "Jalur 7: metode bayar dari Midtrans disimpan dan invoice dikirim", "notifikasi Midtrans lunas dengan jenis pembayaran GoPay", "Metode tercatat 'GoPay', invoice tidak memuat nomor VA", tes=["test_snap.TestMethodFromTheGateway", "test_billing.TestPaying::the_invoice_is_emailed"]),
    C("label metode (payments.method_label), V(G) 12", "Setiap jenis pembayaran Midtrans menghasilkan label yang tepat", "bank_transfer BCA/BNI/BRI/Permata, QRIS, GoPay, ShopeePay, kartu, dan jenis tak dikenal", "Label sesuai (mis. 'Virtual Account BCA', 'QRIS'), jenis tak dikenal tidak membuat galat", tes=["test_snap.TestMethodLabel"]),

    G("4. Pemeriksaan ulang status pembayaran (refresh, _reconcile, sweep)"),
    C(RF, "Jalur 1: notifikasi terlewat, Midtrans mencatat lunas saat pesanan dibaca", "pesanan pending, Midtrans: settlement nominal sama", "Status paid dan paket langsung berlaku", tes=["test_billing.TestStatusReconciliation::missed_is_settled", "test_billing.TestStatusReconciliation::the_history_list_also"]),
    C(RF, "Jalur 2: nominal Midtrans berbeda dari pesanan", "Midtrans lunas Rp1.000 untuk pesanan Rp29.000", "Tidak diterapkan, kejadian ditolak dicatat tanpa data pribadi", tes=["test_billing.TestStatusReconciliation::wrong_amount", "test_payment_check.TestWiderReconciliation::a_wrong_amount"]),
    C(RF, "Jalur 3: Midtrans menolak atau gagal", "status deny", "Pesanan menjadi failed", tes=["test_billing.TestStatusReconciliation::gateway_denial"]),
    C(RF, "Jalur 4: masih menunggu di Midtrans", "status pending", "Tetap pending", tes=["test_billing.TestStatusReconciliation::still_pending"]),
    C(RF, "Jalur 5: Midtrans tidak merespons", "galat jaringan", "Status pesanan tidak berubah", tes=["test_billing.TestStatusReconciliation::gateway_failure", "test_payment_check.TestWiderReconciliation::a_gateway_failure"]),
    C(RF, "Jalur 6: pesanan lewat batas waktu tetapi dibayar di Midtrans", "pending lewat expires_at, Midtrans lunas", "Dicatat paid, bukan kedaluwarsa", tes=["test_billing.TestStatusReconciliation::an_overdue_order_paid"]),
    C(RF, "Jalur 7: pesanan simulasi atau yang sudah selesai tidak ditanyakan", "provider simulated atau status paid", "Tidak ada panggilan ke Midtrans", tes=["test_billing.TestStatusReconciliation::finished_and_simulated", "test_payment_check.TestWiderReconciliation::a_simulated_order", "test_payment_check.TestWiderReconciliation::a_paid_order_is_never_asked"]),
    C(RF, "Jalur 8: status akhir baru (expired/cancelled/failed) dicek ulang, hanya jawaban lunas yang berlaku", "pesanan expired umur 1 hari, Midtrans: settlement", "Menjadi paid dan paket berlaku", tes=["test_payment_check.TestWiderReconciliation::a_recent_final_order", "test_payment_check.TestWiderReconciliation::only_a_paid_answer"]),
    C(RF, "Nilai batas umur pesanan: hari ke-7 masih dicek, hari ke-8 tidak", "pesanan expired umur 7 dan 8 hari", "Umur 7 hari ditanyakan, 8 hari tidak", tes=["test_payment_check.TestWiderReconciliation::the_seventh_day", "test_payment_check.TestWiderReconciliation::older_than_seven_days"]),
    C(SW, "Jalur 1: penyedia bukan Midtrans", "mode simulasi", "Mengembalikan (0, 0), tidak ada panggilan", tes=["test_reminders.TestThePaymentSweep::without_midtrans", "test_reminders.TestThePaymentSweep::a_simulated_order_is_never_asked"]),
    C(SW, "Jalur 2: pesanan menunggu atau status akhir 7 hari terakhir diperiksa; yang lunas dihitung", "pesanan pending, Midtrans lunas", "(diperiksa 1, lunas 1), invoice terkirim", tes=["test_reminders.TestThePaymentSweep::a_missed_payment", "test_reminders.TestThePaymentSweep::a_recent_final_order"]),
    C(SW, "Jalur 3: pesanan lama, sudah lunas, atau Midtrans tidak lunas tidak dihitung lunas", "umur 8 hari / paid / Midtrans pending / nominal beda / Midtrans mati", "Tidak ada yang berubah menjadi paid", tes=["test_reminders.TestThePaymentSweep::older_than_seven", "test_reminders.TestThePaymentSweep::a_paid_order", "test_reminders.TestThePaymentSweep::does_not_call_paid", "test_reminders.TestThePaymentSweep::a_different_amount", "test_reminders.TestThePaymentSweep::a_gateway_failure"]),
    C(SW, "Batas jumlah pesanan per panggilan", "103 pesanan pending", "Paling banyak 100 diperiksa, terbaru lebih dulu", tes=["test_reminders.TestThePaymentSweep::at_most_one_hundred"]),

    G("5. Notifikasi Midtrans (webhook) dan checkout"),
    C(WH, "Jalur 1: kunci Midtrans belum diatur di server", "POST notifikasi tanpa server key", "404 (endpoint tersembunyi)", tes=["test_billing.TestWebhook::it_is_hidden"]),
    C(WH, "Jalur 2: tanda tangan salah, kunci lain, atau tidak ada", "signature_key tidak cocok", "403 'Signature tidak valid.'", tes=["test_billing.TestWebhook::a_wrong_signature", "test_billing.TestWebhook::another_key", "test_billing.TestWebhook::a_missing_signature"]),
    C(WH, "Jalur 3: pesanan tidak ada atau berasal dari simulasi", "order_id tidak dikenal / pesanan simulated", "404", tes=["test_billing.TestWebhook::unknown_orders", "test_billing.TestWebhook::simulated_orders_cannot"]),
    C(WH, "Jalur 4: nominal tidak cocok atau tidak terbaca", "gross_amount salah / 'abc'", "400 'Nominal tidak cocok.' dan kejadian ditolak dicatat", tes=["test_billing.TestWebhook::an_amount_that_does_not_match", "test_billing.TestWebhook::an_unreadable_amount"]),
    C(WH, "Jalur 5: settlement atau capture", "transaction_status settlement dan capture", "Pesanan paid dan diterapkan", tes=["test_billing.TestWebhook::settlement_pays", "test_billing.TestWebhook::capture_also"]),
    C(WH, "Jalur 6: notifikasi yang sama datang dua kali", "settlement diulang", "Diterapkan sekali saja", tes=["test_billing.TestWebhook::a_repeated_notification"]),
    C(WH, "Jalur 7: status akhir lain (expire, cancel, deny, failure)", "empat status akhir", "Status dicatat tanpa menerapkan pembelian", tes=["test_billing.TestWebhook::other_final_statuses"]),
    C(WH, "Jalur 8: notifikasi pending, status tak dikenal, atau kedaluwarsa terlambat", "pending / status aneh / expire setelah lunas", "Tidak ada perubahan, pembayaran yang sudah lunas tidak dibatalkan", tes=["test_billing.TestWebhook::a_pending_notification", "test_billing.TestWebhook::an_unknown_status", "test_billing.TestWebhook::a_late_expiry"]),
    C(CO, "Jalur 1: aturan paket (tidak boleh turun paket, High tidak beli analisis tambahan)", "High memilih Middle; High memilih pay_per_check", "400 dengan pesan Bahasa Indonesia", tes=["test_billing.TestCheckout::a_user_cannot_buy_a_lower_plan", "test_billing.TestCheckout::high_cannot_buy_extra_analyses"]),
    C(CO, "Jalur 2: checkout tanpa bank (Snap) membuat pesanan dengan token dan tanpa nomor VA", "kind upgrade tanpa bank", "201, snap_token terisi, bank dan va_number kosong", tes=["test_snap.TestCheckoutWithoutBank", "test_snap.TestMidtransCheckoutWithoutBank"]),
    C(CO, "Jalur 3: pesanan menunggu yang sama dipakai ulang", "dua kali checkout dengan isi sama", "Kedua kali mengembalikan pesanan yang sama (200), tanpa panggilan Snap kedua", tes=["test_snap.TestReuseOfPendingOrders"]),
    C(CO, "Jalur 4: checkout dengan bank membuat Virtual Account", "bank bca/bni/bri/permata", "Nomor VA dengan awalan tiap bank", tes=["test_billing.TestCheckout::each_bank_has", "test_billing.TestMidtransCheckout"]),
    C(CO, "Jalur 5: Midtrans tidak tersedia atau gagal", "kunci belum ada di server publik / gateway galat", "503 atau 502 dengan pesan ramah, tidak ada pesanan tersimpan", tes=["test_billing.TestSimulationOnlyOnLocalhost::checkout_is_refused", "test_billing.TestMidtransCheckout", "test_snap.TestCheckoutWithoutBank::unavailable_outside_localhost"]),

    G("6. Pengingat langganan dan penjadwal harian"),
    C(RM, "Jalur 1: paket berakhir dalam 3 hari", "Middle berakhir 2 hari lagi", "Satu email pengingat terkirim", tes=["test_reminders.TestWhoIsReminded::a_plan_ending_within"]),
    C(RM, "Jalur 2: batas jendela 3 hari", "berakhir 2,99 hari dan 3,5 hari", "2,99 diingatkan, 3,5 tidak", tes=["test_reminders.TestWhoIsReminded::the_window_is_three_days"]),
    C(RM, "Jalur 3: akun yang dilewati", "paket lama, sudah berakhir, free, tanpa tanggal, ditangguhkan, terhapus", "Tidak ada email", tes=["test_reminders.TestWhoIsReminded"]),
    C(RM, "Jalur 4: sudah diingatkan untuk masa berlaku yang sama", "dua kali dijalankan", "Email hanya sekali per masa berlaku", tes=["test_reminders.TestOncePerPeriod::a_second_run", "test_reminders.TestOncePerPeriod::the_end_date_is_remembered"]),
    C(RM, "Jalur 5: perpanjangan membuat masa berlaku baru", "bayar lagi lalu mendekati akhir", "Pengingat baru terkirim pada masa berlaku yang baru", tes=["test_reminders.TestOncePerPeriod::a_renewal", "test_reminders.TestOncePerPeriod::paying_early"]),
    C(CR, "Jalur 1: rahasia belum diatur di server", "CRON_SECRET kosong", "404, endpoint seolah tidak ada", tes=["test_reminders.TestTheDailyEndpoint::without_a_configured_secret"]),
    C(CR, "Jalur 2: header rahasia salah, kosong, atau hanya token pengguna", "X-Cron-Secret salah / tanpa header", "403", tes=["test_reminders.TestTheDailyEndpoint::a_missing_or_wrong_secret", "test_reminders.TestTheDailyEndpoint::a_user_token"]),
    C(CR, "Jalur 3: rahasia benar menjalankan pengingat dan penyapu", "header benar", "200 berisi reminders_sent, payments_checked, payments_paid", tes=["test_reminders.TestTheDailyEndpoint::it_reports", "test_reminders.TestTheDailyEndpoint::calling_it_twice"]),
    C(CR, "Jalur 4: metode selain POST", "GET /internal/daily", "405", tes=["test_reminders.TestTheDailyEndpoint::the_get_method"]),
    C("angka perlu dicek (overview)", "Hitung pesanan menunggu yang lewat batas waktu", "pesanan pending lewat expires_at; pesanan admin; status lain", "Hanya pesanan pengguna biasa yang pending dan terlambat dihitung, tidak mengikuti filter periode", tes=["test_reminders.TestNeedsCheck"]),

    G("7. Penangguhan akun (UC-16)"),
    C(MK, "Penyamaran email", "pengguna.asli@example.com; ab@gmail.com; x@gmail.com; rana@kampus.ac.id; tanpa-domain", "p***i@e***.com; a***@g***.com; x***@g***.com; r***a@k***.id; t***", tes=["test_suspend.TestMasking"]),
    C("pencarian akun (account_admin.lookup)", "Hanya email yang persis, tanpa memandang huruf besar dan spasi tepi", "' Pengguna.ASLI@Example.com ', 'pengguna', '@example.com'", "Persis ketemu, sebagian 404, akun terhapus 404, hasil tersamarkan", tes=["test_suspend.TestLookup"]),
    C(SU, "Jalur 1: akun tidak ada atau sudah terhapus", "id 99999 / akun terhapus", "404 'Akun tidak ditemukan.'", tes=["test_suspend.TestSuspend::an_unknown_account", "test_suspend.TestSuspend::a_deleted_account"]),
    C(SU, "Jalur 2: akun admin atau diri sendiri", "target role admin", "400 'Akun admin tidak bisa ditangguhkan.'", tes=["test_suspend.TestSuspend::an_admin_cannot", "test_suspend.TestSuspend::an_admin_cannot_suspend_themselves"]),
    C(SU, "Jalur 3: sudah ditangguhkan", "tangguhkan dua kali", "409 dan audit hanya satu baris", tes=["test_suspend.TestSuspend::suspending_twice"]),
    C(SU, "Jalur 4: berhasil", "alasan 'Mengunggah konten yang melanggar aturan'", "is_active salah, token lama 401, login 403, audit tercatat, email berisi alasan, data pengguna tidak berubah", tes=["test_suspend.TestSuspend::the_account_is_switched_off", "test_suspend.TestSuspend::the_old_token", "test_suspend.TestSuspend::login_says", "test_suspend.TestSuspend::the_audit_row", "test_suspend.TestSuspend::the_owner_gets", "test_suspend.TestSuspend::the_persons_data"]),
    C(SU, "Aturan panjang alasan (nilai batas 4, 5, 255, 256)", "alasan 4, 5, 255, dan 256 karakter, kosong, spasi saja", "4, 256, kosong, dan spasi ditolak 422; 5 dan 255 diterima", tes=["test_suspend.TestSuspend::the_reason_length_rules", "test_suspend.TestSuspend::the_reason_is_trimmed"]),
    C(RE, "Jalur 1: akun aktif, tidak ada, atau terhapus", "aktifkan akun yang aktif / id tak ada / akun terhapus", "409 / 404 / 404", tes=["test_suspend.TestReactivate::an_active_account", "test_suspend.TestReactivate::an_unknown_account", "test_suspend.TestReactivate::a_deleted_account"]),
    C(RE, "Jalur 2: berhasil dengan atau tanpa alasan", "alasan kosong atau terisi", "is_active benar, login berfungsi, paket tetap seperti semula, audit dan email tercatat", tes=["test_suspend.TestReactivate::the_account_works_again", "test_suspend.TestReactivate::the_reason_is_optional", "test_suspend.TestReactivate::the_audit_row_and_the_email", "test_suspend.TestReactivate::the_paid_plan"]),
    C("log audit (account_admin.audit), V(G) 4", "Daftar tindakan terbaru dengan email tersamarkan", "limit 3, 20 (bawaan), 0, 101", "Urut terbaru, limit dihormati dan dibatasi 1 sampai 100, baris dengan akun terhapus tetap tampil", tes=["test_suspend.TestAuditLog"]),
    C("akses panel akun", "Tanpa login, bukan admin", "4 endpoint UC-16", "401 tanpa login, 403 bukan admin", tes=["test_suspend.TestAccess"]),

    G("8. Hapus akun (soft delete)"),
    C(DA, "Jalur 1: akun tanpa e-book", "akun baru dihapus", "Baris akun dianonimkan, deletion_log tercatat", tes=["test_soft_delete.TestTheAccountRowStays", "test_profile.TestDeleteAccount::the_same_email_can_register_again"]),
    C(DA, "Jalur 2: akun dengan e-book, seri, kuota, profil sensitivitas, gambar", "akun lengkap dihapus", "Semua isi bacaan hilang permanen, berkas gambar ikut terhapus", tes=["test_soft_delete.TestWhatIsKeptAndWhatGoes", "test_profile.TestDeleteAccount::the_picture_files", "test_cascade_delete"]),
    C(DA, "Jalur 3: transaksi dipertahankan sebagai bukti", "akun punya transaksi dan riwayat kejadian", "Transaksi dan kejadian tetap, menunjuk akun anonim", tes=["test_soft_delete.TestWhatIsKeptAndWhatGoes::transactions_and_their_events", "test_profile.TestDeleteAccount::the_account_is_anonymised"]),
    C(DA, "Jalur 4: kata sandi salah atau tidak ada", "DELETE /auth/me dengan sandi salah", "400 'Kata sandi salah.', tidak ada yang berubah dan tidak tercatat", tes=["test_profile.TestDeleteAccount::a_wrong_password", "test_profile.TestDeleteAccount::the_password_is_required", "test_soft_delete.TestTheAccountRowStays::a_wrong_password"]),
    C(DA, "Jalur 5: catatan penghapusan tanpa identitas", "hapus akun dan hapus e-book", "deletion_log memuat angka saja, tanpa judul, nama, atau email", tes=["test_soft_delete.TestDeletionLog"]),
    C(DA, "Dampak pada angka admin", "akun terhapus", "Tidak dihitung sebagai pengguna, transaksinya tetap dihitung", tes=["test_soft_delete.TestAdminSeesTheRightNumbers"]),

    G("9. Keamanan, login, dan pemeriksaan jenis dokumen"),
    C(SE, "Jalur 1: tanpa token", "GET /auth/me tanpa header", "401 'Silakan masuk terlebih dahulu.'", tes=["test_auth_boundaries.TestTokens::a_missing_token", "test_auth_boundaries.TestTokens::the_wrong_scheme"]),
    C(SE, "Jalur 2: token kedaluwarsa", "exp di masa lalu", "401 'Sesi berakhir. Silakan masuk lagi.'", tes=["test_auth_boundaries.TestTokens::an_expired_token"]),
    C(SE, "Jalur 3: token rusak, kunci lain, atau tanpa sub yang valid", "'bukan-token', kunci tanda tangan lain, sub kosong", "401 'Sesi tidak valid. Silakan masuk lagi.'", tes=["test_auth_boundaries.TestTokens::a_malformed_token", "test_auth_boundaries.TestTokens::a_token_signed", "test_auth_boundaries.TestTokens::a_token_without"]),
    C(SE, "Jalur 4: akun tidak ada atau tidak aktif", "token sah untuk akun dihapus atau ditangguhkan", "401 'Akun tidak ditemukan atau tidak aktif.'", tes=["test_auth_boundaries.TestTokens::a_token_for_a_user", "test_auth_boundaries.TestTokens::a_token_of_an_inactive", "test_admin.TestAkses::test_admin_tidak_aktif_ditolak"]),
    C(SE, "Jalur 5: token sah", "token baru", "200 dan data akun", tes=["test_auth_boundaries.TestTokens::a_valid_token_works"]),
    C("akses admin (security.require_admin)", "Hanya peran admin", "pengguna biasa, admin, pengguna mencoba mengangkat diri", "403 / 200 / peran tidak berubah", tes=["test_admin.TestAkses"]),
    C(LO, "Jalur 1: email tidak terdaftar", "email asing", "401 pesan generik", tes=["test_auth_boundaries.TestLoginFailures::an_unknown_email"]),
    C(LO, "Jalur 2: kata sandi salah", "sandi salah", "401 'Email atau kata sandi salah.'", tes=["test_auth_boundaries.TestLoginFailures::a_wrong_password"]),
    C(LO, "Jalur 3: akun nonaktif atau ditangguhkan", "sandi benar, is_active salah", "403 'Akun ditangguhkan...'", tes=["test_auth_boundaries.TestLoginFailures::an_inactive", "test_suspend.TestSuspend::login_says"]),
    C(LO, "Jalur 4: berhasil", "email dan sandi benar (email boleh huruf besar)", "200 dengan token dan data pengguna", tes=["test_auth_boundaries.TestLoginFailures::the_answer_carries", "test_auth_boundaries.TestLoginFailures::the_email_may_be_typed"]),
    C(CL, "Jalur 1: pemeriksaan dimatikan, AI belum dikonfigurasi, atau tidak ada teks", "DOCUMENT_TYPE_CHECK=false; tanpa 9router/OpenAI/Gemini; daftar paragraf kosong", "Dianggap novel tanpa memanggil LLM", tes=["test_not_novel.TestClassify::a_disabled_check", "test_not_novel.TestClassify::without_a_configured_ai", "test_not_novel.TestClassify::nothing_to_check"]),
    C(CL, "Jalur 2: cerita dan bukan cerita", "cuplikan novel / cuplikan artikel", "novel / other", tes=["test_not_novel.TestClassify::a_story_is_a_novel", "test_not_novel.TestClassify::a_non_story_is_other"]),
    C(CL, "Jalur 3: LLM galat atau jawaban tak terbaca", "galat layanan, 'bukan json', '[]', jenis tak dikenal", "Dianggap novel (gagal-buka)", tes=["test_not_novel.TestClassify::a_failing_service", "test_not_novel.TestClassify::an_unreadable"]),
    C(CL, "Jalur 4: batas waktu pemeriksaan EPUB", "timeout 0,05 detik, jawaban 0,6 detik", "Dianggap novel dan peringatan dicatat; tanpa batas, jawaban ditunggu", tes=["test_not_novel.TestTimeout"]),
    C(CL, "Cuplikan dikirim aman (awal, tengah, akhir; kata eksplisit disamarkan)", "buku panjang", "3 potong cuplikan, kata seksual disamarkan, teks ditandai sebagai data", tes=["test_not_novel.TestSample", "test_not_novel.TestClassify::the_text_is_marked", "test_not_novel.TestClassify::one_call_with"]),
    C(UP, "Jalur format, ukuran, dan isi unggahan", "ekstensi/ content-type salah, EPUB rusak, DRM, tanpa teks, PDF rusak", "400 dengan pesan Bahasa Indonesia, berkas sementara selalu dihapus", tes=["test_upload_endpoint.TestRejections"]),
    C(UP, "Jalur berhasil EPUB dan PDF", "EPUB dan PDF novel", "201, status queued (EPUB) atau reading (PDF), bab dan paragraf tersimpan berurutan", tes=["test_upload_endpoint.TestSuccess", "test_pdf_reading.TestUploadEndpoint"]),
    C(UP, "Jalur bukan novel", "EPUB atau PDF artikel", "Status not_novel, tanpa teks tersimpan dan tanpa kuota", tes=["test_not_novel.TestUpload", "test_not_novel.TestLocks"]),

    G("10. Statistik admin dan pembacaan"),
    C(OV, "Periode 30 hari, tahun, dan bulan", "tanpa parameter / year / year dan month", "Kelompok harian atau bulanan terisi nol bila kosong, label periode benar, tahun tersedia", tes=["test_admin_period.TestDefaultMode", "test_admin_period.TestMonthMode", "test_admin_period.TestYearMode", "test_admin_period.TestAvailableYears"]),
    C(OV, "Parameter tidak valid dan akses", "year di luar 2000 sampai 2100, month 0 atau 13, month tanpa year", "422 dengan pesan, 401 tanpa token, 403 bukan admin", tes=["test_admin_period.TestParameters"]),
    C(OV, "Privasi: tanpa identitas dan tanpa akun admin", "data pengguna dan admin", "Respons tidak memuat nama, email, judul; admin tidak dihitung", tes=["test_admin_period.TestPrivacy", "test_admin_period.TestAdminDataIsExcluded", "test_admin.TestPrivasi"]),
    C(OV, "Kuota per bulan", "bulan terpilih, tahun saja", "at_limit dihitung untuk bulan itu, null untuk satu tahun penuh", tes=["test_admin_period.TestQuotaPerMonth", "test_admin.TestKuota"]),
    C("penyamaran Safe Mode (reading)", "Ambang seksual 0,5 dan profil sensitivitas pribadi (High)", "skor 0,49 / 0,5 / 0,95; ambang 0,1 sampai 0,95 dan null", "Disamarkan bila skor ≥ ambang; di luar rentang ditolak; profil pribadi hanya untuk High", tes=["test_reading_safe_mode"]),
]
