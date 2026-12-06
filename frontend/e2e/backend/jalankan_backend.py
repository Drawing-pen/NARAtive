import json
import os
import re
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
E2E = HERE.parent
BACKEND = E2E.parent.parent / "backend"
DATA = E2E / ".data"
PORT = int(os.environ.get("E2E_BACKEND_PORT", "8765"))
ROUTER_PORT = int(os.environ.get("E2E_ROUTER_PORT", "8799"))
FRONTEND = os.environ.get("E2E_FRONTEND_URL", "http://localhost:5174")
OUTBOX = DATA / "outbox.jsonl"
PASSWORD = "sandi-uji-123"
CRON_SECRET = "rahasia-e2e"

if DATA.exists():
    shutil.rmtree(DATA, ignore_errors=True)
(DATA / "uploads").mkdir(parents=True)
(DATA / "fixtures").mkdir(parents=True)

os.environ.update({
    "DATABASE_URL": f"sqlite:///{(DATA / 'e2e.db').as_posix()}",
    "SECRET_KEY": "kunci-e2e-minimal-32-karakter-aaaaaaaaaaaa",
    "UPLOAD_DIR": str(DATA / "uploads"),
    "CORS_ORIGINS": FRONTEND,
    "FRONTEND_URL": FRONTEND,
    "GEMINI_API_KEY": "",
    "ROUTER_BASE_URL": f"http://127.0.0.1:{ROUTER_PORT}/v1",
    "ROUTER_API_KEY": "kunci-e2e",
    "ROUTER_MODEL": "model-e2e",
    "MIDTRANS_SERVER_KEY": "",
    "MIDTRANS_CLIENT_KEY": "",
    "SMTP_HOST": "",
    "DEV_UNLOCK_ALL_TIERS": "false",
    "CRON_SECRET": CRON_SECRET,
    "DOCUMENT_TYPE_CHECK": "true",
    "DOCUMENT_TYPE_TIMEOUT": "30",
    "OCR_ENGINE": "tesseract",
    "ACCESS_TOKEN_MINUTES": "1440",
})
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))

LINE = re.compile(r"^\[(\d+)\] (.*)$", re.MULTILINE)
BAB = re.compile(r'<bab nomor="(\d+)"')
PLAIN = "Rangkuman uji gabungan."


def scenes_for(prompt: str) -> dict:
    scenes = []
    for number, text in LINE.findall(prompt):
        if "ADEGAN-UJI-INTIM" in text:
            scenes.append({"dari": int(number), "sampai": int(number), "jenis": "seksual", "tingkat": 3})
        elif "ADEGAN-UJI-KERAS" in text:
            scenes.append({"dari": int(number), "sampai": int(number), "jenis": "kekerasan", "tingkat": 2})
    return {"adegan": scenes}


def answer(system: str, prompt: str) -> dict:
    if '"adegan"' in system:
        return scenes_for(prompt)
    if '"jenis"' in system and "bukan_cerita" in system:
        kind = "bukan_cerita" if "ARTIKEL-ILMIAH-UJI" in prompt else "cerita"
        return {"jenis": kind, "alasan": "Jawaban tiruan untuk pengujian."}
    if '"bab"' in system:
        return {"bab": [{"nomor": int(n), "rangkuman": f"Rangkuman uji bab {n}."} for n in BAB.findall(prompt)]}
    if '"kerumitan_konflik"' in system:
        return {"kerumitan_konflik": 4, "berat_tema": 3, "beban_membaca": 2, "alasan": "Penilaian tiruan untuk pengujian."}
    return {}


class Router(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(size) or b"{}")
        messages = payload.get("messages") or [{}, {}]
        system = str(messages[0].get("content", ""))
        content = messages[-1].get("content", "")
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if part.get("type") == "text")
        if '"adegan"' in system and "LAMBAT-UJI" in str(content):
            time.sleep(20)
        reply = json.dumps(answer(system, str(content)), ensure_ascii=False) if "response_format" in payload else PLAIN
        body = json.dumps({
            "choices": [{"message": {"content": reply}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_router():
    server = ThreadingHTTPServer(("127.0.0.1", ROUTER_PORT), Router)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def paragraph(tag: str, number: int) -> str:
    base = "Rana berjalan menyusuri lorong panjang itu sambil mengingat percakapan semalam dengan ibunya. "
    return f"{tag} {number}. " + (base * 7)[:560]


def build_fixtures():
    from tests.builders import make_epub, make_pdf

    def chapter(index, tags):
        paras = "".join(f"<p>{paragraph(tag, index * 10 + n)}</p>" for n, tag in enumerate(tags, start=1))
        return (f"bab{index}.xhtml", f"<h1>Bab {index}</h1>{paras}")

    novel = make_epub([
        chapter(1, ["Cerita", "Cerita", "Cerita", "Cerita"]),
        chapter(2, ["ADEGAN-UJI-INTIM", "ADEGAN-UJI-INTIM", "Cerita", "ADEGAN-UJI-KERAS"]),
        chapter(3, ["Cerita", "Cerita", "Cerita", "Cerita"]),
    ])
    (DATA / "fixtures" / "novel.epub").write_bytes(novel)
    artikel = make_epub([chapter(1, ["ARTIKEL-ILMIAH-UJI"] * 4), chapter(2, ["ARTIKEL-ILMIAH-UJI"] * 4)])
    (DATA / "fixtures" / "artikel.epub").write_bytes(artikel)
    (DATA / "fixtures" / "pendek.epub").write_bytes(make_epub([chapter(1, ["ADEGAN-UJI-INTIM"])]))
    (DATA / "fixtures" / "lambat.epub").write_bytes(make_epub([chapter(1, ["LAMBAT-UJI"] * 4), chapter(2, ["LAMBAT-UJI"] * 4)]))
    pages = [f"Bab {n}\n\n" + paragraph("Cerita", n) for n in range(1, 52)]
    (DATA / "fixtures" / "panjang.pdf").write_bytes(make_pdf(pages))
    (DATA / "fixtures" / "catatan.txt").write_text("bukan buku", encoding="utf-8")


def patch_mailer():
    from app.services import mailer

    def capture(to, subject, body, html=None, attachments=None):
        names = [name for name, _, _ in attachments or []]
        with OUTBOX.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"to": to, "subject": subject, "body": body, "attachments": names}, ensure_ascii=False) + "\n")

    mailer.send = capture


def seed():
    from app.core.security import hash_password
    from app.db import models
    from app.db.database import Base, SessionLocal, engine

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        accounts = [("standard", "free", "user"), ("middle", "middle", "user"), ("high", "high", "user"), ("admin", "free", "admin")]
        for name, tier, role in accounts:
            db.add(models.User(name=f"Uji {name.title()}", email=f"{name}@example.com", password_hash=hash_password(PASSWORD), tier=tier, role=role))
        db.commit()


def main():
    patch_mailer()
    start_router()
    build_fixtures()
    seed()
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
