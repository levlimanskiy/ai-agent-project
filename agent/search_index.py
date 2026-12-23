import math
import re
from collections import Counter

from .config import ROOT

_RULES = (ROOT / "shop" / "rules.md").read_text(encoding="utf-8")
_COURSES = (ROOT / "shop" / "courses.md").read_text(encoding="utf-8")

_N = 3  # character n-gram size


def _ngrams(text):
    text = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if len(text) < _N:
        return [text] if text else []
    return [text[i:i + _N] for i in range(len(text) - _N + 1)]


def _chunk(text, kind):
    passages = []
    title = None
    lines = []

    def flush():
        if title is not None and lines:
            body = " ".join(l.strip() for l in lines if l.strip())
            passages.append({
                "id": f"{kind}-{len(passages)}",
                "kind": kind,
                "title": title,
                "text": body,
            })

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            title = line[3:].strip()
            lines = []
        elif line.startswith("# "):
            continue  # top-level doc title, not a passage
        elif title is not None:
            lines.append(line)
    flush()
    return passages


_PASSAGES = _chunk(_COURSES, "course") + _chunk(_RULES, "rule")


class TfidfEmbedder:
    def __init__(self, passages):
        self._passages = passages
        self._doc_ngrams = [_ngrams(p["title"] + " " + p["text"]) for p in passages]
        self._df = Counter()
        for ngs in self._doc_ngrams:
            for g in set(ngs):
                self._df[g] += 1
        self._n = len(passages)

    def vector(self, text):
        tf = Counter(_ngrams(text))
        vec = {}
        for g, c in tf.items():
            idf = math.log((self._n + 1) / (self._df.get(g, 0) + 1)) + 1.0
            vec[g] = (1.0 + math.log(c)) * idf
        return vec

    def embed(self, texts):
        return [self.vector(t) for t in texts]


def _embedder():
    return TfidfEmbedder(_PASSAGES)


def _cosine(a, b):
    if not a or not b:
        return 0.0
    if isinstance(a, dict) or isinstance(b, dict):
        if not isinstance(a, dict):
            a = dict(enumerate(a))
        if not isinstance(b, dict):
            b = dict(enumerate(b))
        dot = sum(w * b.get(t, 0.0) for t, w in a.items())
        if dot == 0:
            return 0.0
        na = math.sqrt(sum(w * w for w in a.values()))
        nb = math.sqrt(sum(w * w for w in b.values()))
        return dot / (na * nb)
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def search(query, db_path=None, top_k=5):
    query = (query or "").strip()
    if not query:
        return {"ok": True, "courses": [], "rules_and_courses": []}

    emb = _embedder()
    texts = [p["title"] + " " + p["text"] for p in _PASSAGES]
    vectors = emb.embed([query] + texts)
    qvec = vectors[0]

    scored = [(_cosine(qvec, vectors[i + 1]), _PASSAGES[i]) for i in range(len(_PASSAGES))]
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [f"{p['title']}: {p['text']}" for s, p in scored[:top_k] if s > 0]

    courses = []
    if db_path:
        from . import db
        con = db.connect(db_path)
        try:
            rows = con.execute("SELECT title, price, start_date, status FROM courses").fetchall()
        finally:
            con.close()
        for r in rows:
            if _cosine(qvec, emb.vector(r["title"])) > 0.1:
                courses.append(dict(r))

    return {"ok": True, "courses": courses, "rules_and_courses": top}
