import hashlib
import json
import logging
import threading
from collections import defaultdict
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import Chapter, Character, CharacterRelation, Collection, Document
from app.services import character_ai
from app.services.whole_book import NOT_DONE

log = logging.getLogger("uvicorn.error")

MAX_MERGE_ENTRIES = 60
BIODATA_CHARS = 200
NO_AI = "Penggabungan lewat AI butuh layanan AI (9router atau Gemini) di server."
NO_CHARACTERS = "Deteksi tokoh tiap bagian dulu. Belum ada tokoh: "
RELATION_PRIORITY = ("pasangan", "keluarga", "sahabat", "musuh", "teman", "kenalan")
MAX_ALIASES = 255


def _key(name: str) -> str:
    return " ".join((name or "").split()).casefold().strip(" .,;:!?\"'“”‘’«»…-—")


def _names(char: Character) -> list[str]:
    names = [char.name] + [a.strip() for a in (char.aliases or "").split(",")]
    return [n for n in names if n and _key(n)]


def _parts(db: Session, col: Collection) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.collection_id == col.id).order_by(Document.position, Document.id)))


def ensure_ready(parts: list[Document]) -> None:
    unfinished = [p.title for p in parts if p.status != "done"]
    if unfinished:
        raise HTTPException(status.HTTP_409_CONFLICT, NOT_DONE + ", ".join(unfinished) + ".")
    without = [p.title for p in parts if p.characters_status not in ("done", "partial")]
    if without:
        raise HTTPException(status.HTTP_409_CONFLICT, NO_CHARACTERS + ", ".join(without) + ".")


def chapter_offsets(db: Session, parts: list[Document]) -> tuple[dict[int, int], list[dict]]:
    offsets, listing, total = {}, [], 0
    for part in parts:
        offsets[part.id] = total
        for chapter in db.scalars(select(Chapter).where(Chapter.document_id == part.id).order_by(Chapter.number)):
            total += 1
            listing.append({"number": total, "title": chapter.title, "summary": None, "summary_source": None})
    return offsets, listing


def chapters(db: Session, col: Collection) -> list[dict]:
    parts = _parts(db, col)
    ensure_ready(parts)
    return chapter_offsets(db, parts)[1]


def _groups(chars: list[Character]) -> dict[int, int]:
    parent = {c.id: c.id for c in chars}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    per_part: dict[tuple[int, str], set[int]] = defaultdict(set)
    for c in chars:
        for n in _names(c):
            per_part[(c.document_id, _key(n))].add(c.id)
    ambiguous = {k for k, ids in per_part.items() if len(ids) > 1}
    seen: dict[str, int] = {}
    for c in chars:
        for n in {_key(n) for n in _names(c)}:
            if (c.document_id, n) in ambiguous:
                continue
            if n in seen:
                parent[find(c.id)] = find(seen[n])
            else:
                seen[n] = c.id
    return {c.id: find(c.id) for c in chars}


def _load(db: Session, parts: list[Document]) -> list[Character]:
    order = {p.id: n for n, p in enumerate(parts)}
    chars = list(db.scalars(select(Character).where(Character.document_id.in_([p.id for p in parts]))))
    chars.sort(key=lambda c: (-c.mention_count, order[c.document_id], c.id))
    return chars


def basis(parts: list[Document], chars: list[Character]) -> str:
    lines = sorted(f"{c.id}|{c.document_id}|{_key(c.name)}|{c.aliases or ''}" for c in chars)
    lines.append("bagian:" + ",".join(str(p.id) for p in parts))
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _stored(col: Collection) -> list[list[int]]:
    try:
        data = json.loads(col.characters_merge or "[]")
    except ValueError:
        return []
    return [[i for i in group if isinstance(i, int)] for group in data if isinstance(group, list)]


def _disjoint(roots: list[int], parts_of: dict[int, set[int]]) -> bool:
    seen: set[int] = set()
    for root in roots:
        if seen & parts_of[root]:
            return False
        seen |= parts_of[root]
    return True


def _roots_parts(chars: list[Character], root_of: dict[int, int]) -> dict[int, set[int]]:
    parts_of: dict[int, set[int]] = defaultdict(set)
    for c in chars:
        parts_of[root_of[c.id]].add(c.document_id)
    return parts_of


def _apply_ai(chars: list[Character], root_of: dict[int, int], groups: list[list[int]]) -> dict[int, int]:
    result = dict(root_of)
    for group in groups:
        roots = list(dict.fromkeys(result[i] for i in group if i in result))
        if len(roots) < 2 or not _disjoint(roots, _roots_parts(chars, result)):
            continue
        target = roots[0]
        for cid, root in result.items():
            if root in roots[1:]:
                result[cid] = target
    return result


def merge_status(db: Session, col: Collection) -> dict:
    parts = _parts(db, col)
    ready = bool(parts) and all(p.status == "done" and p.characters_status in ("done", "partial") for p in parts)
    has = col.characters_merge is not None
    current = has and col.characters_merge_basis == basis(parts, _load(db, parts))
    return {
        "status": col.characters_merge_status, "at": col.characters_merge_at, "merged": len(_stored(col)),
        "applied": current, "outdated": has and not current,
        "ready": ready, "available": character_ai.available(),
    }


def _entries(chars: list[Character], root_of: dict[int, int]) -> tuple[list[dict], list[int]]:
    members: dict[int, list[Character]] = defaultdict(list)
    for c in chars:
        members[root_of[c.id]].append(c)
    ranked = sorted(members.values(), key=lambda g: -sum(c.mention_count for c in g))[:MAX_MERGE_ENTRIES]
    entries, roots = [], []
    for index, group in enumerate(ranked):
        top = max(group, key=lambda c: (c.mention_count, -c.id))
        names = []
        for c in group:
            for n in _names(c):
                if _key(n) != _key(top.name) and n not in names:
                    names.append(n)
        entries.append({
            "id": index, "name": top.name, "count": sum(c.mention_count for c in group), "aliases": names,
            "roles": [(top.biodata or "")[:BIODATA_CHARS]] if top.biodata else [],
        })
        roots.append(root_of[top.id])
    return entries, roots


def run_merge(collection_id: int) -> None:
    db = SessionLocal()
    try:
        col = db.get(Collection, collection_id)
        if col is None:
            return
        parts = _parts(db, col)
        chars = _load(db, parts)
        if not parts or any(p.status != "done" or p.characters_status not in ("done", "partial") for p in parts):
            col.characters_merge_status = "failed"
            db.commit()
            return
        current = basis(parts, chars)
        root_of = _groups(chars)
        entries, roots = _entries(chars, root_of)
        answer = character_ai.merge_safe(entries) if entries else []
        if answer is None:
            col.characters_merge_status = "failed"
            db.commit()
            return
        parts_of = _roots_parts(chars, root_of)
        accepted: list[list[int]] = []
        for item in answer:
            picked = list(dict.fromkeys(roots[i] for i in item["ids"] if 0 <= i < len(roots)))
            if len(picked) >= 2 and _disjoint(picked, parts_of):
                accepted.append(sorted(c.id for c in chars if root_of[c.id] in picked))
        col.characters_merge = json.dumps(accepted)
        col.characters_merge_status, col.characters_merge_at, col.characters_merge_basis = "done", datetime.utcnow(), current
        db.commit()
    except Exception:
        log.exception("Penyatuan tokoh AI seri %s berhenti karena galat", collection_id)
        db.rollback()
        col = db.get(Collection, collection_id)
        if col is not None:
            col.characters_merge_status = "failed"
            db.commit()
    finally:
        db.close()


def start_merge(collection_id: int) -> None:
    threading.Thread(target=run_merge, args=(collection_id,), name=f"whole-characters-{collection_id}", daemon=True).start()


def reset_stale() -> None:
    with SessionLocal() as db:
        for col in db.query(Collection).filter(Collection.characters_merge_status == "running"):
            col.characters_merge_status = "failed"
        db.commit()


def build(db: Session, col: Collection) -> dict:
    parts = _parts(db, col)
    ensure_ready(parts)
    offsets, _ = chapter_offsets(db, parts)
    chars = _load(db, parts)
    root_of = _groups(chars)
    if col.characters_merge and col.characters_merge_basis == basis(parts, chars):
        root_of = _apply_ai(chars, root_of, _stored(col))

    members: dict[int, list[Character]] = defaultdict(list)
    for c in chars:
        members[root_of[c.id]].append(c)

    merged, rep_of = [], {}
    for group in members.values():
        top = max(group, key=lambda c: (c.mention_count, -c.id))
        photo = next((c for c in group if c.has_photo), None)
        rep = (photo or top).id
        aliases, known = [], {_key(top.name)}
        for c in group:
            for n in _names(c):
                if _key(n) not in known:
                    known.add(_key(n))
                    aliases.append(n)
        merged.append({
            "id": rep, "name": top.name, "biodata": top.biodata, "mention_count": sum(c.mention_count for c in group),
            "aliases": ", ".join(aliases)[:MAX_ALIASES] or None, "has_photo": photo is not None,
        })
        for c in group:
            rep_of[c.id] = rep
    merged.sort(key=lambda m: (-m["mention_count"], m["id"]))

    rows = db.execute(
        select(CharacterRelation, Chapter.number, Chapter.document_id)
        .join(Chapter, Chapter.id == CharacterRelation.chapter_id)
        .where(Chapter.document_id.in_([p.id for p in parts]))
    ).all()
    joined: dict[tuple[int, int, int], dict] = {}
    for rel, number, doc_id in rows:
        a, b = rep_of.get(rel.character_a_id), rep_of.get(rel.character_b_id)
        if a is None or b is None or a == b:
            continue
        a, b = min(a, b), max(a, b)
        key = (number + offsets[doc_id], a, b)
        entry = joined.setdefault(key, {"type": rel.relation_type, "weight": 0})
        entry["weight"] += rel.weight
        if _rank(rel.relation_type) < _rank(entry["type"]):
            entry["type"] = rel.relation_type
    relations = [
        {"chapter": ch, "a": a, "b": b, "type": v["type"], "weight": v["weight"]} for (ch, a, b), v in sorted(joined.items())
    ]
    return {"status": "done", "progress": None, "characters": merged, "relations": relations}


def _rank(kind: str) -> int:
    return RELATION_PRIORITY.index(kind) if kind in RELATION_PRIORITY else len(RELATION_PRIORITY)


def photo_path(db: Session, col: Collection, character_id: int) -> str | None:
    parts = _parts(db, col)
    char = db.get(Character, character_id)
    if char is None or char.document_id not in {p.id for p in parts} or not char.photo_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tokoh tidak ditemukan.")
    return char.photo_path
