import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

import openpyxl
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
JUNIT = HERE.parent.parent / "backend" / "hasil_pytest.xml"
PLAYWRIGHT = HERE.parent.parent / "frontend" / "e2e" / "hasil.json"
OUT = HERE / "NARAtive_Test_Case.xlsx"

from data_whitebox import WHITEBOX  # noqa: E402
from data_blackbox_api import BLACKBOX_API  # noqa: E402
from data_blackbox_ui import BLACKBOX_UI  # noqa: E402
from data_blackbox_pw import BLACKBOX_PW  # noqa: E402
from data_blackbox_tambahan import BLACKBOX_TAMBAHAN  # noqa: E402
from data_blackbox_ocr import BLACKBOX_OCR  # noqa: E402
from data_blackbox_utuh import BLACKBOX_UTUH  # noqa: E402

FONT = "Century Gothic"
ENV_LOKAL = "Lokal: pytest, database uji SQLite, LLM dan Midtrans palsu (tanpa menyentuh layanan nyata)"
ENV_PW = "Lokal: Playwright (Chromium), backend uji dengan SQLite, LLM tiruan, pembayaran simulasi, email ditangkap"
ENV_WEB = "Web final: narativedef.netlify.app (Netlify) + Fly.io, Chrome di Windows 11"
PW_RESULTS = [{}, None]
HEADERS = [
    "Test Case ID", "Fitur", "Jenis Skenario", "Skenario", "Input Data", "Expected Results", "Actual Results", "Test Environment",
    "Metode", "Tanggal Testing", "Execution Status", "Bug Severity", "Bug Priority", "Notes",
]
WIDTHS = [11, 20, 14, 52, 38, 46, 38, 30, 12, 15, 13, 12, 12, 34]
THIN = Side(style="thin", color="FFBFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD_FILL = PatternFill("solid", fgColor="FFE4F3FF")
META_FILL = PatternFill("solid", fgColor="FFE4F6FD")
GROUP_FILL = PatternFill("solid", fgColor="FFF2F2F2")


SAD_WORDS = (
    "ditolak", "tolak", "gagal", "salah", "tidak bisa", "tidak boleh", "terkunci", "kedaluwarsa", "tidak ditemukan", "tidak valid",
    "kosong", "melebihi", "habis", "400", "401", "402", "403", "404", "409", "413", "422", "429", "502", "503", "error", "galat",
    "tidak didukung", "tidak cocok", "sudah terdaftar", "tidak bisa",
)


def infer_kind(case):
    text = f"{case['skenario']} {case['expected']}".lower()
    if any(word in case["skenario"].lower() for word in ("nilai batas", "batas ", "(batas")):
        return "Nilai batas"
    if any(word in text for word in SAD_WORDS):
        return "Sad path"
    return "Happy path"


def load_results():
    root = ET.parse(JUNIT).getroot()
    suite = root.find("testsuite")
    stamp = datetime.fromisoformat(suite.get("timestamp")[:19]).date()
    tests = []
    for tc in root.iter("testcase"):
        bad = any(tc.find(tag) is not None for tag in ("failure", "error", "skipped"))
        tests.append((tc.get("classname").replace("tests.", ""), tc.get("name"), not bad))
    return stamp, tests


def load_playwright():
    if not PLAYWRIGHT.exists():
        return {}, None
    data = json.loads(PLAYWRIGHT.read_text(encoding="utf-8"))
    day = datetime.fromisoformat(data["stats"]["startTime"].replace("Z", "+00:00")).astimezone().date()
    found = {}

    def walk(suite, file):
        for spec in suite.get("specs", []):
            for test in spec.get("tests", []):
                for result in test.get("results", []):
                    error = ""
                    if result.get("errors"):
                        error = re.sub(r"\[[0-9;]*m", "", result["errors"][0].get("message", "")).strip().splitlines()[0][:160]
                    found[spec["title"]] = {"ok": result["status"] == "passed", "ms": result.get("duration", 0), "file": file, "project": test.get("projectName"), "error": error}
        for child in suite.get("suites", []):
            walk(child, file)

    for top in data["suites"]:
        walk(top, top.get("file") or top["title"])
    return found, day


def resolve(mapping, tests):
    found = []
    for item in mapping:
        prefix, _, needle = item.partition("::")
        hit = [t for t in tests if (t[0] == prefix or t[0].startswith(prefix + ".")) and (not needle or needle in t[1])]
        found.extend(hit)
    unique, seen = [], set()
    for t in found:
        if (t[0], t[1]) not in seen:
            seen.add((t[0], t[1]))
            unique.append(t)
    return unique


def fill_playwright(case, results, day, missing):
    hit = results.get(case["pw"])
    if hit is None:
        missing.append((case["id"], case["pw"]))
        return ("Tes Playwright untuk skenario ini belum ada di hasil jalan terakhir (e2e/hasil.json).", None, None)
    seconds = f"{hit['ms'] / 1000:.1f}".replace(".", ",")
    if hit["ok"]:
        return (f"Tes Playwright lulus ({hit['file']}, proyek {hit['project']}, {seconds} detik).", "PASS", day)
    return (f"Tes Playwright GAGAL ({hit['file']}, proyek {hit['project']}): {hit['error']}", "FAIL", day)


def fill_automatic(case, tests, stamp, missing):
    if case.get("pw"):
        return fill_playwright(case, PW_RESULTS[0], PW_RESULTS[1], missing)
    mapping = case.get("tes")
    if not mapping:
        return None
    found = resolve(mapping, tests)
    if not found:
        missing.append((case["id"], mapping))
        return ("Tes otomatis untuk skenario ini baru ditulis dan belum ada di hasil jalan terakhir. Jalankan ulang pytest lalu susun ulang berkas ini.", None, None)
    failed = [t for t in found if not t[2]]
    places = sorted({t[0] for t in found})
    where = "; ".join(places[:3]) + (f" (+{len(places) - 3} lainnya)" if len(places) > 3 else "")
    if failed:
        return (f"{len(failed)} dari {len(found)} tes otomatis GAGAL ({where}).", "FAIL", stamp)
    return (f"Semua {len(found)} tes otomatis lulus ({where}).", "PASS", stamp)


def build_sheet(wb, title, heading, objective, cases, prefix, tests, stamp, missing):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws["B2"] = heading
    ws["B2"].font = Font(name=FONT, size=22, bold=True)
    meta = [
        ("PROJECT NAME", "NARAtive (sistem penilaian konten dan eksplorasi naratif e-book)", "VERSION", "1.0.0"),
        ("TEST OBJECTIVE", objective, "PRIORITY", "High"),
    ]
    row = 3
    for label_a, value_a, label_b, value_b in meta:
        ws.cell(row, 2, label_a).font = Font(name=FONT, size=9, bold=True)
        ws.cell(row + 1, 2, value_a).font = Font(name=FONT, size=11)
        ws.merge_cells(start_row=row + 1, start_column=2, end_row=row + 1, end_column=7)
        ws.cell(row, 8, label_b).font = Font(name=FONT, size=9, bold=True)
        ws.cell(row + 1, 8, value_b).font = Font(name=FONT, size=11)
        ws.merge_cells(start_row=row + 1, start_column=8, end_row=row + 1, end_column=9)
        for col in range(2, 10):
            ws.cell(row + 1, col).fill = META_FILL
            ws.cell(row + 1, col).alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[row + 1].height = 32
        row += 2
    header_row = 8
    for i, head in enumerate(HEADERS):
        cell = ws.cell(header_row, 2 + i, head)
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.fill = HEAD_FILL
        cell.border = BORDER
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[header_row].height = 34
    for i, width in enumerate(WIDTHS):
        ws.column_dimensions[openpyxl.utils.get_column_letter(2 + i)].width = width
    ws.column_dimensions["A"].width = 3

    r = header_row + 1
    n = 0
    for case in cases:
        if "grup" in case:
            ws.cell(r, 2, case["grup"]).font = Font(name=FONT, size=10, bold=True)
            for col in range(2, 2 + len(HEADERS)):
                ws.cell(r, col).fill = GROUP_FILL
                ws.cell(r, col).border = BORDER
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=1 + len(HEADERS))
            r += 1
            continue
        n += 1
        case["id"] = f"{prefix}{n:03d}"
        auto = fill_automatic(case, tests, stamp, missing)
        actual, status, tanggal = auto if auto else ("", None, None)
        manual = case["metode"] == "Manual"
        env = case.get("env") or (ENV_WEB if manual else ENV_PW if case.get("pw") else ENV_LOKAL)
        sev = "N/A" if status == "PASS" else None
        values = [
            case["id"], case["fitur"], case.get("jenis") or infer_kind(case), case["skenario"], case["input"], case["expected"], actual, env, case["metode"],
            tanggal, status, sev, sev, case.get("catatan", ""),
        ]
        for i, value in enumerate(values):
            cell = ws.cell(r, 2 + i, value)
            cell.font = Font(name=FONT, size=10)
            cell.border = BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if i in (0, 2, 8, 9, 10, 11, 12) else "left")
            if i == 9 and value is not None:
                cell.number_format = "dd/mm/yyyy"
        r += 1
    last = r - 1
    spare = last + 150

    def validation(options, col):
        letter = openpyxl.utils.get_column_letter(col)
        dv = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
        dv.add(f"{letter}{header_row + 1}:{letter}{spare}")
        ws.add_data_validation(dv)

    validation("Happy path,Sad path,Nilai batas", 4)
    validation("Manual,Playwright,Pytest", 10)
    validation("PASS,PASS WITH NOTES,FAIL", 12)
    validation("N/A,Low,Medium,High,Critical", 13)
    validation("N/A,Low,Medium,High,Critical", 14)
    body = f"B{header_row + 1}:O{spare}"
    ws.conditional_formatting.add(body, FormulaRule(formula=[f'$L{header_row + 1}="FAIL"'], fill=PatternFill("solid", bgColor="FFFFA289")))
    green = PatternFill("solid", bgColor="FFB6FBF5")
    ws.conditional_formatting.add(f"L{header_row + 1}:L{spare}", FormulaRule(formula=[f'$L{header_row + 1}="PASS"'], fill=green))
    ws.conditional_formatting.add(f"L{header_row + 1}:L{spare}", FormulaRule(formula=[f'$L{header_row + 1}="FAIL"'], fill=PatternFill("solid", bgColor="FFFF3A1E")))
    ws.conditional_formatting.add(f"L{header_row + 1}:L{spare}", FormulaRule(formula=[f'$L{header_row + 1}="PASS WITH NOTES"'], fill=PatternFill("solid", bgColor="FFFFE699")))
    colors = {"N/A": "FFDBE2E5", "Low": "FF00EAF0", "Medium": "FFFFC000", "High": "FFFF6B00", "Critical": "FFEA0034"}
    for label, color in colors.items():
        ws.conditional_formatting.add(
            f"M{header_row + 1}:N{spare}", FormulaRule(formula=[f'M{header_row + 1}="{label}"'], fill=PatternFill("solid", bgColor=color))
        )
    ws.freeze_panes = f"C{header_row + 1}"
    ws.auto_filter.ref = f"B{header_row}:O{last}"
    return ws, header_row + 1, last


def build_guide(wb):
    ws = wb.create_sheet("Panduan")
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 110
    ws["B2"] = "Panduan Mengisi Test Case"
    ws["B2"].font = Font(name=FONT, size=22, bold=True)
    rows = [
        ("Isi lembar", "White Box = pengujian berdasarkan isi kode (tiap jalur dan percabangan fungsi penting). Black Box = pengujian dari sisi pengguna dan API (partisi ekuivalen, nilai batas, alur layar). Rekap = hitungan otomatis."),
        ("Jenis Skenario", "Happy path = jalur normal yang diharapkan berhasil. Sad path = jalur yang sengaja dibuat salah atau bermasalah (input ngawur, akses terlarang, gangguan) dan harus ditolak dengan baik. Nilai batas = tepat di, tepat di bawah, dan tepat di atas sebuah batas. Pastikan tiap fitur punya ketiganya; saring kolom ini untuk memeriksa. Untuk kasus yang kutulis lebih awal, jenisnya diperkirakan otomatis dari kata-kata di skenario; bila kamu merasa kurang tepat, ubah lewat dropdown."),
        ("Metode", "Pytest = dijalankan otomatis di laptop, hasilnya sudah terisi. Manual = kamu jalankan sendiri di web final lalu isi kolom Actual Results, Tanggal Testing, dan Execution Status. Playwright = disiapkan di dropdown bila nanti ada alur yang diotomatiskan."),
        ("Kolom yang kamu isi (Manual)", "Actual Results (apa yang sebenarnya terjadi), Tanggal Testing, Execution Status (PASS bila sama dengan Expected Results, FAIL bila beda). Bila FAIL, isi Bug Severity dan Bug Priority, lalu catat di Notes."),
        ("Arti Bug Severity", "Low = tampilan kecil, tidak mengganggu. Medium = fitur jalan tapi ada yang salah. High = fitur penting tidak jalan. Critical = sistem rusak, data salah, atau uang salah."),
        ("Arti Bug Priority", "Seberapa cepat harus diperbaiki: Low (nanti), Medium (sebelum presentasi bila sempat), High (harus sebelum presentasi), Critical (sekarang)."),
        ("Akun uji", "Siapkan 3 akun dengan alias email Gmail: nama+uji1@gmail.com (Standard), nama+uji2@gmail.com (dipakai membeli paket Middle dan High), nama+uji3@gmail.com (dijadikan admin lewat flyctl). Alias masuk ke kotak masuk yang sama, jadi kode verifikasi tetap sampai."),
        ("Berkas uji", "EPUB novel: Frankenstein.epub (General). EPUB dewasa: FannyHill.epub (Explicit). PDF novel teks: Tere_Liye_Matahari.pdf.pdf (255 halaman, untuk uji batas halaman). PDF bukan novel: Comparison of Machine Learning and AutoML Algorithms for Android Malware Detection.pdf. PDF tulisan tangan: 11241076_Wajib Tulis DML.pdf. Semuanya ada di folder system design dan system design/analysis test."),
        ("Pembayaran di web final", "Pembayaran memakai Midtrans mode sandbox (bukan uang sungguhan). Setelah jendela pembayaran terbuka, pilih metode lalu selesaikan lewat simulator Midtrans (Midtrans Mock Payment / Simulator) sesuai metode yang dipilih. Pesan di jendela pembayaran milik Midtrans, bukan NARAtive."),
        ("Cron harian", "Untuk menguji pengingat langganan dan penyapu pembayaran, panggil di cmd: curl -X POST -H \"X-Cron-Secret: ISI_RAHASIA\" https://narative-api-ipl26.fly.dev/internal/daily . Tanpa header hasilnya 403, tanpa rahasia di server hasilnya 404."),
        ("Kasus yang merusak", "Skenario berlabel [MERUSAK] menghapus atau mengubah data (hapus akun, tangguhkan akun). Lakukan hanya pada akun uji, dan paling akhir."),
        ("Hasil Pytest", "Dijalankan pada 27 November 2026: 1856 tes, 0 gagal, 0 dilewati, cakupan baris 89,5% (lihat PENGUJIAN_WHITEBOX.md). Kolom Actual Results kasus Pytest diisi otomatis dari berkas hasil_pytest.xml."),
        ("Memperbarui berkas ini", "Jalankan ulang pytest (perintah di PENGUJIAN_WHITEBOX.md), lalu di folder backend: .venv\\Scripts\\python.exe ..\\docs\\pengujian\\susun_test_case.py . Jangan jalankan ulang setelah kamu mulai mengisi hasil manual di Google Sheets, karena berkas baru akan kosong lagi di kolom manual."),
    ]
    r = 4
    for key, text in rows:
        ws.cell(r, 2, key).font = Font(name=FONT, size=10, bold=True)
        ws.cell(r, 3, text).font = Font(name=FONT, size=10)
        for col in (2, 3):
            ws.cell(r, col).alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(r, col).border = BORDER
            ws.cell(r, col).fill = META_FILL if col == 2 else PatternFill()
        r += 1
    return ws


def build_summary(wb, parts):
    ws = wb.create_sheet("Rekap", 0)
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 26
    for col in "CDEFGHIJ":
        ws.column_dimensions[col].width = 14
    ws["B2"] = "Rekap Pengujian NARAtive"
    ws["B2"].font = Font(name=FONT, size=22, bold=True)
    ws["B3"] = "Angka di bawah dihitung otomatis dari lembar White Box dan Black Box, jadi ikut berubah saat kamu mengisi hasil uji manual."
    ws["B3"].font = Font(name=FONT, size=10, italic=True)
    heads = ["Lembar", "Jumlah kasus", "Pytest", "Manual", "Playwright", "PASS", "FAIL", "Belum diuji", "% selesai"]
    for i, head in enumerate(heads):
        cell = ws.cell(5, 2 + i, head)
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.fill = HEAD_FILL
        cell.border = BORDER
        cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    r = 6
    for name, first, last in parts:
        q = f"'{name}'!"
        ids = f"{q}$B${first}:$B${last}"
        metode = f"{q}$J${first}:$J${last}"
        status = f"{q}$L${first}:$L${last}"
        formulas = [
            name,
            f'=COUNTIF({ids},"?*")-COUNTIF({ids},"* *")',
            f'=COUNTIF({metode},"Pytest")',
            f'=COUNTIF({metode},"Manual")',
            f'=COUNTIF({metode},"Playwright")',
            f'=COUNTIF({status},"PASS")+COUNTIF({status},"PASS WITH NOTES")',
            f'=COUNTIF({status},"FAIL")',
            f"=C{r}-G{r}-H{r}",
            f"=IF(C{r}=0,0,(G{r}+H{r})/C{r})",
        ]
        for i, value in enumerate(formulas):
            cell = ws.cell(r, 2 + i, value)
            cell.font = Font(name=FONT, size=10)
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="left" if i == 0 else "center")
            if i == 8:
                cell.number_format = "0%"
        r += 1
    ws.cell(r, 2, "Total").font = Font(name=FONT, size=10, bold=True)
    for col in range(3, 10):
        letter = openpyxl.utils.get_column_letter(col)
        cell = ws.cell(r, col, f"=SUM({letter}6:{letter}{r - 1})")
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.alignment = Alignment(horizontal="center")
    for col in range(2, 11):
        ws.cell(r, col).border = BORDER
    pct = ws.cell(r, 10, f"=IF(C{r}=0,0,(G{r}+H{r})/C{r})")
    pct.number_format = "0%"
    pct.font = Font(name=FONT, size=10, bold=True)
    pct.alignment = Alignment(horizontal="center")
    r += 3
    ws.cell(r - 1, 2, "Jumlah kasus per jenis skenario").font = Font(name=FONT, size=12, bold=True)
    for i, head in enumerate(["Lembar", "Happy path", "Sad path", "Nilai batas"]):
        cell = ws.cell(r, 2 + i, head)
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.fill = HEAD_FILL
        cell.border = BORDER
        cell.alignment = Alignment(horizontal="center")
    for name, first, last in parts:
        r += 1
        ws.cell(r, 2, name).font = Font(name=FONT, size=10)
        for i, kind in enumerate(["Happy path", "Sad path", "Nilai batas"]):
            cell = ws.cell(r, 3 + i, f"=COUNTIF('{name}'!$D${first}:$D${last},\"{kind}\")")
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(horizontal="center")
        for col in range(2, 6):
            ws.cell(r, col).border = BORDER
    return ws


def main():
    stamp, tests = load_results()
    PW_RESULTS[0], PW_RESULTS[1] = load_playwright()
    missing = []
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    parts = []
    sheets = [
        ("White Box", "White Box Test Case", "Memastikan setiap jalur dan percabangan pada fungsi-fungsi penting (rating, kuota, pembayaran, penangguhan akun, keamanan) berjalan benar, berdasarkan isi kode.", WHITEBOX, "WB"),
        ("Black Box", "Black Box Test Case", "Memastikan sistem berperilaku sesuai SPEC dari sisi pengguna dan API: partisi ekuivalen, nilai batas, aturan tier, dan alur layar di web final.", BLACKBOX_API + BLACKBOX_UI + BLACKBOX_TAMBAHAN + BLACKBOX_PW + BLACKBOX_OCR + BLACKBOX_UTUH, "BB"),
    ]
    for title, heading, objective, cases, prefix in sheets:
        ws, first, last = build_sheet(wb, title, heading, objective, cases, prefix, tests, stamp, missing)
        parts.append((title, first, last))
    build_guide(wb)
    build_summary(wb, parts)
    wb.save(OUT)
    total = sum(1 for _, cases in [(s[0], s[3]) for s in sheets] for c in cases if "grup" not in c)
    print(f"Tersimpan: {OUT}")
    print(f"Jumlah kasus: {total}; hasil pytest dibaca dari {JUNIT.name} ({len(tests)} tes, tanggal {stamp}); Playwright: {len(PW_RESULTS[0])} tes ({PW_RESULTS[1]})")
    if missing:
        print("Kasus yang tesnya belum ada di hasil jalan terakhir:")
        for case_id, mapping in missing:
            print(" ", case_id, mapping)


if __name__ == "__main__":
    main()
