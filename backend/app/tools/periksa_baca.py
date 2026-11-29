import os
import sys
import time

import pymupdf

from app.extraction.ocr import page_needs_ocr, tesseract_binary
from app.extraction.reader import read_document


def main() -> None:
    path = sys.argv[1]
    sample = int(sys.argv[2]) if len(sys.argv) > 2 else 15
    size_mb = os.path.getsize(path) / 1048576
    with pymupdf.open(path) as pdf:
        total = len(pdf)
        encrypted = pdf.needs_pass
        texts = [pdf[i].get_text("text") for i in range(total)]
        images = sum(1 for i in range(total) if pdf[i].get_images())
    empty = [i + 1 for i, t in enumerate(texts) if page_needs_ocr(t)]
    chars = sum(len(t) for t in texts)
    print(f"Berkas      : {os.path.basename(path)} ({size_mb:.2f} MB)")
    print(f"Halaman     : {total} | berkata sandi: {encrypted}")
    print(f"Halaman berisi gambar : {images}")
    print(f"Halaman tanpa teks (perlu baca khusus): {len(empty)} ({100 * len(empty) / max(total, 1):.0f}%)")
    print(f"Rata-rata karakter per halaman: {chars / max(total, 1):.0f} | total karakter: {chars}")
    print(f"Perkiraan potongan analisis AI (20.000 karakter): {chars // 20000 + 1}")
    print(f"Tesseract terpasang: {bool(tesseract_binary())}")
    if empty:
        print(f"Contoh halaman tanpa teks: {empty[:12]}")
    started = time.perf_counter()
    with pymupdf.open(path) as pdf:
        for i in range(min(sample, total)):
            pdf[i].get_text("text")
    print(f"Ekstraksi teks {min(sample, total)} halaman pertama: {time.perf_counter() - started:.2f} detik")
    started = time.perf_counter()
    parsed = read_document(path, ".pdf")
    took = time.perf_counter() - started
    print(f"Penguraian seluruh berkas (tanpa pembacaan khusus): {took:.1f} detik -> {len(parsed.blocks)} paragraf, {len(parsed.titles)} bab (parser {parsed.parser})")


main()
