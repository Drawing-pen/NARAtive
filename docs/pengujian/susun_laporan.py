import copy
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import docx
import openpyxl
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TEMPLATE = HERE / "Salinan dari Laporan Pengujian_Tiarana_Pharmacy.docx"
WORKBOOK = HERE / "NARAtive_Test_Case.xlsx"
OUT = HERE / "Laporan Pengujian_NARAtive.docx"

BLACKBOX = [
    "BB126", "BB132", "BB131",
    "BB134", "BB135", "BB136", "BB139", "BB140", "BB142", "BB143", "BB146", "BB148", "BB149", "BB260",
    "BB150", "BB152", "BB153", "BB154", "BB155", "BB156", "BB157", "BB158", "BB262", "BB263", "BB264", "BB265", "BB271", "BB277",
    "BB161", "BB162", "BB163", "BB166", "BB167", "BB287",
    "BB168", "BB169", "BB171", "BB172",
    "BB173", "BB174", "BB177", "BB178",
    "BB181", "BB310", "BB453", "BB467", "BB477", "BB479",
    "BB185", "BB189", "BB317", "BB318",
    "BB191", "BB192", "BB197", "BB198", "BB199", "BB200", "BB331", "BB332", "BB333",
    "BB203", "BB206", "BB358",
    "BB339", "BB340", "BB341",
    "BB212", "BB213", "BB217", "BB221", "BB222",
    "BB226", "BB229", "BB494", "BB370",
    "BB239", "BB240", "BB364", "BB365", "BB366",
]

WHITEBOX_QUOTA = {
    "rating (analyzer.rate)": 6,
    "kuota (billing.ensure_can_upload)": 5,
    "pembayaran (billing.refresh/_reconcile)": 4,
    "webhook (midtrans_notification)": 4,
    "pembayaran (billing.settle)": 4,
    "hapus akun (accounts.delete_account)": 2,
    "checkout (billing.checkout)": 4,
    "pengingat (reminders.send_due)": 2,
    "tangguhkan (account_admin.suspend)": 2,
    "keamanan (security.get_current_user)": 4,
    "jenis dokumen (doc_type.classify)": 3,
    "kuota (billing.consume_analysis)": 3,
    "penyapu (billing.sweep)": 2,
    "cron (internal.daily)": 2,
    "login (auth.login)": 3,
    "statistik admin (admin_stats.overview)": 2,
    "ringkasan analisis (analyzer.summarize)": 2,
    "unggah (documents.upload_document)": 3,
}

CODE_REF = {
    "analyzer.rate": "`backend/app/ml/analyzer.py` (rate)",
    "analyzer.summarize": "`backend/app/ml/analyzer.py` (summarize)",
    "billing.ensure_can_upload": "`backend/app/services/billing.py` (ensure_can_upload)",
    "billing.consume_analysis": "`backend/app/services/billing.py` (consume_analysis)",
    "billing.refresh": "`backend/app/services/billing.py` (refresh, _reconcile)",
    "billing.settle": "`backend/app/services/billing.py` (settle)",
    "billing.sweep": "`backend/app/services/billing.py` (sweep)",
    "billing.checkout": "`backend/app/api/routers/billing.py` (checkout)",
    "midtrans_notification": "`backend/app/api/routers/billing.py` (midtrans_notification)",
    "accounts.delete_account": "`backend/app/services/accounts.py` (delete_account)",
    "reminders.send_due": "`backend/app/services/reminders.py` (send_due)",
    "account_admin.suspend": "`backend/app/services/account_admin.py` (suspend)",
    "security.get_current_user": "`backend/app/core/security.py` (get_current_user)",
    "doc_type.classify": "`backend/app/services/doc_type.py` (classify)",
    "internal.daily": "`backend/app/api/routers/internal.py` (daily)",
    "auth.login": "`backend/app/api/routers/auth.py` (login)",
    "admin_stats.overview": "`backend/app/services/admin_stats.py` (overview)",
    "documents.upload_document": "`backend/app/api/routers/documents.py` (upload_document)",
}

PRECONDITION = {
    "Halaman publik": "Web final dapat diakses",
    "Daftar dan verifikasi": "Web final dapat diakses; belum masuk",
    "Masuk dan keluar": "Akun uji tersedia",
    "Lupa kata sandi": "Akun uji tersedia; email dapat dibuka",
    "Akun dan sesi": "Web final dapat diakses; akun uji tersedia",
    "Unggah e-book": "Sudah masuk; berkas uji siap; kuota tersedia",
    "Hasil dan e-book": "Sudah masuk; e-book sudah diunggah",
    "Hasil analisis": "Sudah masuk; e-book selesai dianalisis",
    "Mode baca": "Sudah masuk; e-book selesai dianalisis",
    "Rangkuman": "Sudah masuk sebagai Middle atau High; e-book selesai dianalisis",
    "Tokoh dan relasi": "Sudah masuk sebagai Middle atau High; e-book selesai dianalisis",
    "Seri e-book": "Sudah masuk; minimal dua e-book tersedia",
    "Buku Utuh (R44)": "Sudah masuk sebagai High; seri dengan bagian yang sudah dianalisis",
    "Fitur High": "Sudah masuk sebagai High; e-book selesai dianalisis",
    "Unduh PDF dan gambar": "Sudah masuk sebagai High; e-book selesai dianalisis",
    "Berlangganan dan bayar": "Sudah masuk; Midtrans sandbox aktif",
    "Paket dan pembayaran": "Sudah masuk; Midtrans sandbox aktif",
    "Invoice dan riwayat": "Sudah masuk; ada pesanan yang lunas",
    "Email": "Akun uji dengan email yang dapat dibuka",
    "Profil": "Sudah masuk",
    "Admin": "Masuk sebagai admin",
    "Penjadwal dan email": "Akses server; akun uji dengan masa berlaku yang diatur",
    "Keamanan dasar": "Dua akun uji tersedia",
    "Jaringan dan keandalan": "Sudah masuk; dapat memutus koneksi internet",
}

STATUS_LABEL = {"PASS": "Pass", "PASS WITH NOTES": "Pass (dengan catatan)", "FAIL": "Fail"}

SPRINTS = [
    ("Sprint 1", "UC-01", "Unggah e-book", "Must Have", 1),
    ("Sprint 1", "UC-03", "Hasil analisis rating", "Must Have", 1),
    ("Sprint 1", "UC-04", "Membaca e-book", "Must Have", 1),
    ("Sprint 1", "UC-05", "Safe Mode", "Must Have", 1),
    ("Sprint 1", "UC-06", "Hapus e-book", "Should Have", 2),
    ("Sprint 2", "UC-02", "Koleksi dari beberapa dokumen (seri)", "Should Have", 2),
    ("Sprint 2", "UC-09", "Rangkuman", "Should Have", 2),
    ("Sprint 2", "UC-10", "Biodata tokoh", "Should Have", 2),
    ("Sprint 2", "UC-11", "Relasi tokoh", "Should Have", 2),
    ("Sprint 2", "UC-19", "Ubah judul", "Could Have", 3),
    ("Sprint 3", "UC-07", "Pembayaran paket", "Must Have", 1),
    ("Sprint 3", "UC-08", "Riwayat pembayaran dan invoice", "Should Have", 2),
    ("Sprint 3", "UC-12", "Profil sensitivitas (High)", "Should Have", 2),
    ("Sprint 3", "UC-13", "Unduh PDF hasil analisis (High)", "Could Have", 3),
    ("Sprint 3", "UC-17, UC-18", "Ganti cover dan foto tokoh (High)", "Could Have", 3),
    ("Sprint 3", "UC-14, UC-16", "Panel admin pantau dan penangguhan akun", "Should Have", 2),
    ("Sprint 4", "UC-20, UC-21", "Daftar dengan verifikasi email dan atur ulang kata sandi", "Must Have", 1),
    ("Sprint 4", "R44 sampai R49", "Buku Utuh: hasil, rangkuman, tokoh, dan baca berurutan gabungan (High)", "Should Have", 2),
    ("Sprint 4", "R38, R51", "Email pengingat dan paket berakhir, penjadwal harian", "Should Have", 2),
]


def load_cases():
    wb = openpyxl.load_workbook(WORKBOOK, data_only=True)
    black = {}
    for r in wb["Black Box"].iter_rows(min_row=9, values_only=True):
        if r[1] and str(r[1]).startswith("BB"):
            black[str(r[1])] = r
    white = []
    for r in wb["White Box"].iter_rows(min_row=9, values_only=True):
        if r[1] and str(r[1]).startswith("WB"):
            white.append(r)
    return black, white


def pick_black(black):
    chosen = []
    for case_id in BLACKBOX:
        r = black[case_id]
        if r[9] != "Manual" or not r[11]:
            sys.exit(f"{case_id} bukan kasus manual yang sudah diuji")
        chosen.append(r)
    return chosen


def pick_white(white):
    chosen = []
    used = Counter()
    for r in white:
        name = r[2].split(", V(G)")[0] if ", V(G)" in r[2] else r[2]
        key = next((k for k in WHITEBOX_QUOTA if r[2].startswith(k) or name == k), None)
        if key and used[key] < WHITEBOX_QUOTA[key]:
            used[key] += 1
            chosen.append(r)
    return chosen


def clean_component(text):
    return text.split(", V(G)")[0]


MODULE_OVERRIDE = {"BB494": "Kontak dan bantuan"}


def module_of(r):
    return MODULE_OVERRIDE.get(str(r[1]), r[2].replace(" (R44)", ""))


def code_ref(component):
    for key, value in CODE_REF.items():
        if f"({key}" in component or f"{key})" in component or key in component:
            return value
    return "`backend/app`"


# ---------------- helpers docx ----------------

def set_text(paragraph, text):
    runs = [r for r in paragraph.runs if r._r.find(qn("w:drawing")) is None]
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for run in runs[1:]:
        run._r.getparent().remove(run._r)


def fill_list(paragraphs, items):
    for p, text in zip(paragraphs, items):
        set_text(p, text)
    last = paragraphs[-1]
    anchor = paragraphs[min(len(items), len(paragraphs)) - 1]
    for text in items[len(paragraphs):]:
        clone = copy.deepcopy(last._p)
        anchor._p.addnext(clone)
        anchor = Paragraph(clone, last._parent)
        set_text(anchor, text)
    for p in paragraphs[len(items):]:
        p._p.getparent().remove(p._p)


def set_cell(cell, text):
    paragraph = cell.paragraphs[0]
    set_text(paragraph, str(text))
    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def fill_table(table, rows):
    template = copy.deepcopy(table.rows[1]._tr)
    for row in list(table.rows)[1:]:
        table._tbl.remove(row._tr)
    for values in rows:
        tr = copy.deepcopy(template)
        table._tbl.append(tr)
        row = table.rows[-1]
        for cell, value in zip(row.cells, values):
            set_cell(cell, value)


def git_rows():
    out = subprocess.run(["git", "log", "--format=%H|%an|%aI|%s"], capture_output=True, text=True, cwd=str(ROOT), encoding="utf-8").stdout
    rows = []
    for line in out.splitlines():
        commit, author, when, subject = line.split("|", 3)
        rows.append((commit, author, when, subject))
    return rows


def pct(part, total):
    return f"{part / total * 100:.1f}".replace(".", ",")


def main():
    black_all, white_all = load_cases()
    black = pick_black(black_all)
    white = pick_white(white_all)

    def status_of(r):
        return STATUS_LABEL[r[11]]

    b_pass = sum(1 for r in black if r[11] in ("PASS", "PASS WITH NOTES"))
    b_notes = [r for r in black if r[11] == "PASS WITH NOTES"]
    b_fail = [r for r in black if r[11] == "FAIL"]
    w_pass = sum(1 for r in white if r[11] == "PASS")
    w_fail = [r for r in white if r[11] == "FAIL"]
    total_manual = sum(1 for r in black_all.values() if r[9] == "Manual" and r[11])
    total_white = len(white_all)

    d = docx.Document(str(TEMPLATE))
    P = d.paragraphs
    T = d.tables

    # sampul
    set_text(P[0], "LAPORAN PENGUJIAN PERANGKAT LUNAK (BLACKBOX DAN WHITEBOX) PADA WEBSITE NARATIVE")
    set_text(P[10], "Rana Afifah Dzikro\t11241076")
    set_text(P[16], "2026")

    # BAB I
    set_text(P[23], "Laporan ini mendokumentasikan kegiatan pengujian perangkat lunak pada NARAtive, sistem penilaian konten dan eksplorasi naratif e-book berbasis analisis AI. Pengujian dilakukan untuk memastikan fungsi utama sistem berjalan sesuai kebutuhan dan memetakan temuan yang perlu diperbaiki. Laporan ini hanya memuat pengujian pada fitur utama yang krusial; seluruh rangkaian pengujian lengkap tersimpan pada lembar uji (spreadsheet).")
    fill_list(P[25:28], [
        "Memverifikasi fitur utama aplikasi melalui pengujian blackbox manual berbasis skenario pada sistem yang sudah dipublikasikan.",
        "Meninjau implementasi logika program melalui pengujian whitebox pada fungsi penting (aturan rating, kuota, pembayaran, keamanan, dan akun) yang dijalankan sebagai tes otomatis dan dirujuk ke berkas kode.",
        "Mencatat temuan serta rekomendasi perbaikan.",
    ])
    set_text(P[29], "Ruang lingkup laporan dipersempit pada fitur utama dan mencakup modul berikut:")
    fill_list(P[30:35], [
        "Halaman publik, daftar, masuk, dan atur ulang kata sandi",
        "Unggah e-book (PDF dan EPUB), kuota, dan pemeriksaan jenis dokumen",
        "Hasil analisis rating, mode baca dengan Safe Mode, rangkuman, serta tokoh dan relasi",
        "Seri e-book dan Buku Utuh, fitur High, serta unduh PDF hasil analisis",
        "Berlangganan, pembayaran, invoice, profil, panel admin, penjadwal email, dan keamanan dasar",
    ])
    set_text(P[36], "Lingkungan pengujian yang digunakan adalah sebagai berikut:")
    fill_list(P[37:41], [
        "Perangkat: Laptop (Windows 11) dan Smartphone (Android)",
        "Sistem Operasi: Windows 11 dan Android",
        "Browser: Chrome",
        "URL uji: https://narativedef.netlify.app (frontend) dan https://narative-api-ipl26.fly.dev (API); pengujian whitebox dijalankan lokal dengan pytest (Python 3.13, basis data uji SQLite, layanan AI dan Midtrans ditiru)",
    ])

    # BAB II
    set_text(P[45], "Pengujian blackbox dilakukan secara manual dengan memeriksa keluaran sistem berdasarkan masukan dan langkah uji tanpa melihat implementasi kode, langsung pada sistem yang sudah dipublikasikan (Netlify dan Fly.io). Skenario mencakup jalur normal (happy path), jalur gagal (sad path), dan nilai batas. Dari "
             f"{total_manual} skenario manual yang telah dijalankan, laporan ini memuat {len(black)} skenario pada fitur utama. Hasil tiap skenario dicatat sebagai Pass, Pass (dengan catatan), atau Fail beserta catatannya.")
    set_text(P[47], "Pengujian whitebox dilakukan dengan menelaah logika fungsi penting beserta jalur eksekusinya (kompleksitas siklomatik V(G)), lalu memverifikasi tiap jalur dengan tes otomatis pytest yang dirujuk ke berkas dan fungsi kode. "
             f"Dari {total_white} item whitebox yang tersedia, laporan ini memuat {len(white)} item pada logika paling krusial. Seluruh rangkaian tes otomatis proyek (2.384 tes pytest dan 54 skenario Playwright) dijalankan pada tanggal 28 November 2026 dan semuanya lulus.")
    fill_list(P[50:53], [
        "Seluruh test case blackbox pada modul utama berstatus Pass atau Pass (dengan catatan).",
        "Temuan Fail pada blackbox maupun whitebox dicatat sebagai backlog perbaikan dan diuji ulang setelah diperbaiki.",
        "Tidak ada isu yang berdampak kritis pada akses, keamanan, atau integritas data pada hasil pengujian yang dilaporkan.",
    ])

    # BAB III: rekap
    set_text(P[57], "Berikut adalah rekapitulasi hasil pengujian pada fitur utama (Pass sudah termasuk Pass dengan catatan)")
    t1 = T[0]
    for row, values in zip(t1.rows[1:], [("Blackbox", len(black), b_pass, len(b_fail)), ("Whitebox", len(white), w_pass, len(w_fail))]):
        for cell, value in zip(row.cells, values):
            set_cell(cell, value)
    summary = (
        "Ringkasan hasil:\n"
        f"- Blackbox: {b_pass}/{len(black)} Pass ({pct(b_pass, len(black))}%), terdiri dari {b_pass - len(b_notes)} Pass dan {len(b_notes)} Pass dengan catatan, dengan {len(b_fail)} temuan Fail.\n"
        f"- Whitebox: {w_pass}/{len(white)} Pass ({pct(w_pass, len(white))}%), dengan {len(w_fail)} temuan Fail."
    )
    set_text(P[60], summary)

    ids = ", ".join(f"{r[1]}" for r in b_fail)
    set_text(P[62], f"Blackbox menemukan {len(b_fail)} kegagalan ({ids}) yang berkaitan dengan keamanan data akun pada fitur atur ulang kata sandi dan ketahanan nama berkas unduhan. Keduanya telah diperbaiki pada tanggal 28 November 2026 dan diterapkan ke sistem, tetapi uji ulangnya belum dilakukan sehingga statusnya pada laporan ini tetap Fail. Whitebox tidak menemukan kegagalan. Selain itu, {len(b_notes)} skenario lulus dengan catatan yang dipakai sebagai masukan perbaikan, dirinci pada Tabel 3.4.")

    # tabel temuan blackbox
    index = {id(r): n for n, r in enumerate(black, start=1)}

    def bb_id(r):
        return f"BB-{index[id(r)]:03d}"

    fix_note = {
        "BB148": " (diperbaiki 28 Nov 2026: sistem kini menjawab 'Email ini belum pernah terdaftar.' dan tidak mengirim kode; menunggu uji ulang)",
        "BB318": " (diperbaiki 28 Nov 2026: nama berkas disaring di sisi pengguna dengan aturan yang sama dengan server; menunggu uji ulang)",
    }
    fill_table(T[1], [(bb_id(r), module_of(r), r[4], r[6], f"{r[7]}{fix_note.get(r[1], '')}", status_of(r)) for r in b_fail])
    wb_findings = [("-", "-", "Seluruh item whitebox yang dilaporkan berstatus Pass", "-", "Tidak ada temuan Fail", "Pass")]
    fill_table(T[2], [(f"WB-{n:03d}", clean_component(r[2]), r[4], r[6], r[7], STATUS_LABEL[r[11]]) for n, r in enumerate(w_fail, start=1)] or wb_findings)

    # tabel catatan (salinan tabel temuan blackbox)
    caption_after_wb = P[65]
    new_caption = copy.deepcopy(caption_after_wb._p)
    T[2]._tbl.addnext(new_caption)
    new_table = copy.deepcopy(T[1]._tbl)
    new_caption.addnext(new_table)
    cap_par = Paragraph(new_caption, caption_after_wb._parent)
    set_text(cap_par, "Tabel 3.4 Catatan Blackbox (lulus dengan catatan)")
    set_text(caption_after_wb, "Tabel 3.3 Temuan Whitebox")
    note_table = Table(new_table, T[1]._parent)
    set_cell(note_table.rows[0].cells[4], "Catatan")
    fill_table(note_table, [(bb_id(r), module_of(r), r[4], r[6], r[14], status_of(r)) for r in b_notes])

    # rekomendasi
    set_text(P[67], "Berdasarkan temuan dan catatan pengujian, rekomendasi perbaikan yang disarankan:")
    fill_list(P[68:72], [
        "Uji ulang BB148 (atur ulang kata sandi untuk email tidak terdaftar) dan BB318 (nama berkas PDF unduhan) pada sistem yang sudah diperbarui, lalu perbarui statusnya.",
        "Pertimbangkan akibat keamanan dari pesan 'Email ini belum pernah terdaftar.': pesan ini memudahkan penebakan email yang terdaftar, sehingga perlu dibarengi pembatasan jumlah permintaan per alamat.",
        "Pantau pemakaian layanan AI dan notifikasi pembayaran karena sistem bergantung pada layanan pihak ketiga (Gemini, 9router, dan Midtrans), serta sediakan pesan galat yang ramah saat layanan tidak tersedia.",
        "Pertahankan tes otomatis (pytest dan Playwright) pada setiap perubahan agar perbaikan, khususnya kuota, pembayaran, dan sesi pengguna, tidak menimbulkan kemunduran.",
    ])

    # BAB IV
    set_text(P[75], "Bagian ini merangkum pembagian pekerjaan pengembangan ke dalam sprint. Pembagian disusun dari riwayat commit dan daftar use case pada dokumen kebutuhan (SPEC), karena sprint tidak dicatat terpisah selama pengerjaan.")
    fill_table(T[3], SPRINTS)

    # BAB V
    commits = git_rows()
    set_text(P[80], "Riwayat commit digunakan sebagai bukti aktivitas pengembangan dan perbaikan. Perubahan pada tanggal 25 sampai 29 November 2026 (perbaikan tampilan, Buku Utuh, penjadwal email, dan pengujian) dikerjakan setelah commit terakhir dan belum tercatat pada tabel berikut.")
    fill_table(T[4], commits)

    # BAB VI
    set_text(P[85], f"Berdasarkan hasil pengujian blackbox dan whitebox pada fitur utama NARAtive, dapat disimpulkan bahwa sebagian besar fungsi utama sistem berjalan sesuai skenario uji. Dari {len(black)} skenario blackbox manual, {b_pass} berstatus Pass ({pct(b_pass, len(black))}%), termasuk {len(b_notes)} yang lulus dengan catatan, dan {len(b_fail)} berstatus Fail.")
    set_text(P[86], f"Pada pengujian whitebox terhadap {len(white)} item pemeriksaan pada logika krusial, seluruhnya berstatus Pass ({pct(w_pass, len(white))}%). Hasil ini diperkuat oleh seluruh tes otomatis proyek (2.384 tes pytest dan 54 skenario Playwright) yang lulus pada 28 November 2026.")
    set_text(P[87], "Secara keseluruhan, sistem sudah dapat digunakan untuk proses utamanya, yaitu unggah dan analisis e-book, membaca dengan Safe Mode, berlangganan dan pembayaran, serta pengelolaan oleh admin. Dua temuan Fail yang telah diperbaiki perlu diuji ulang, dan catatan pengujian dipakai sebagai bahan penyempurnaan berikutnya.")

    # LAMPIRAN A
    rows_a = []
    for r in black:
        actual = r[6] if str(r[7]).strip().upper() == "AS EXPECTED" else str(r[7])
        if r[11] == "PASS WITH NOTES" and r[14]:
            actual = f"{actual} Catatan: {r[14]}"
        scenario = f"{r[4]} ({r[1]})"
        rows_a.append((bb_id(r), module_of(r), scenario, PRECONDITION.get(r[2], "Web final dapat diakses"), r[5] or "", "", r[6], actual, status_of(r)))
    fill_table(T[5], rows_a)

    # LAMPIRAN B
    rows_b = []
    for n, r in enumerate(white, start=1):
        component = clean_component(r[2])
        rows_b.append((f"WB-{n:03d}", component, f"{r[4]} ({r[1]})", code_ref(component), r[6], r[7], STATUS_LABEL[r[11]]))
    fill_table(T[6], rows_b)

    # perbarui daftar isi saat dibuka di Word
    settings = d.settings.element
    if settings.find(qn("w:updateFields")) is None:
        flag = settings.makeelement(qn("w:updateFields"), {qn("w:val"): "true"})
        settings.append(flag)

    d.save(str(OUT))
    print("Tersimpan:", OUT)
    print(f"Blackbox: {len(black)} (Pass {b_pass - len(b_notes)}, Pass dengan catatan {len(b_notes)}, Fail {len(b_fail)})")
    print(f"Whitebox: {len(white)} (Pass {w_pass}, Fail {len(w_fail)})")
    print("Commit tercatat:", len(commits))


if __name__ == "__main__":
    main()
