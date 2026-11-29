import re

MIN_TOKENS = 40
UNSEGMENTED_LETTERS = 200
OTHER_BELOW = 0.06
SAMPLE_CHARS = 30000

INDONESIAN = frozenset(
    "yang dan di ke dari ini itu untuk dengan tidak akan pada adalah juga saya dia kamu mereka ada bisa karena kata lalu sudah tapi atau seperti "
    "kalau apa aku kita kami dalam oleh sebuah lebih sangat telah belum masih hanya harus setelah sebelum ketika saat tetapi namun bahwa jadi "
    "bukan tak pun pernah sedang antara serta sini situ sana mau ingin bagaimana siapa mengapa kenapa dulu nanti".split()
)
ENGLISH = frozenset(
    "the and of to was he she for with as his her on you had not but they at be this have from or by said which what there their were been "
    "would could them then when who will more than into out up about over after back only him one all its our your we my me so no yes if "
    "are is it that".split()
)

_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def detect(texts: list[str]) -> str | None:
    sample = " ".join(texts)[:SAMPLE_CHARS].lower()
    tokens = _WORD.findall(sample)
    if len(tokens) < MIN_TOKENS:
        return "other" if sum(len(t) for t in tokens) >= UNSEGMENTED_LETTERS else None
    id_share = sum(1 for t in tokens if t in INDONESIAN) / len(tokens)
    en_share = sum(1 for t in tokens if t in ENGLISH) / len(tokens)
    if max(id_share, en_share) < OTHER_BELOW:
        return "other"
    return "id" if id_share >= en_share else "en"
