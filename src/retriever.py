"""BM25 retrieval over page chunks, balanced per company."""
import json
import re
from functools import lru_cache

from rank_bm25 import BM25Okapi

from .ingest import CHUNKS, load_config

STOP = set("""a an the of in on for to and or is are was were be been by with as at from
that this these those it its what which who whom how many much does did do has have had
their there than then per during year years fy fiscal company companies report reports
annual give tell me show list please about between compare vs versus versus according
total overall all any each""".split())

# Synonyms so "staff" finds "employees" etc. Keep small and honest.
SYN = {
    "headcount": ["employees", "workforce", "headcount"],
    "employee": ["employees", "workforce", "headcount"],
    "staff": ["employees", "workforce"],
    "attrition": ["attrition"],
    "revenue": ["revenue", "revenues", "income"],
    "margin": ["margin", "ebit", "operating"],
    "profit": ["profit", "net"],
    "ai": ["ai", "artificial", "genai", "generative"],
    "risk": ["risk", "risks"],
    "investment": ["invest"],
    "invest": ["invest"],
    "geography": ["geography", "americas", "europe", "region"],
    "client": ["clients", "customers"],
}


def stem(t: str) -> str:
    """Tiny suffix stripper: investments/invested/investing -> invest."""
    for suf in ("ments", "ment", "ing", "ies", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)] + ("y" if suf == "ies" else "")
    return t


def tokenize(text: str):
    toks = re.findall(r"[a-z0-9][a-z0-9%]*(?:\.[0-9]+)?", text.lower())
    return [stem(t) for t in toks]


def _norm_syn():
    return {stem(k): [stem(x) for x in v] for k, v in SYN.items()}


def content_terms(q: str, aliases_flat):
    raw = re.findall(r"[a-z0-9][a-z0-9%]*", q.lower())
    return [stem(t) for t in raw if t not in STOP and t not in aliases_flat and len(t) > 1]


SYN_S = None


@lru_cache(maxsize=1)
def load_index():
    chunks = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines() if l]
    bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks]) if chunks else None
    return chunks, bm25


def detect_companies(question: str):
    cfg = load_config()
    q = " " + re.sub(r"[^a-z0-9 ]", " ", question.lower()) + " "
    found = [r["company"] for r in cfg["reports"]
             if any(f" {a} " in q for a in r["aliases"] + [r["company"].lower()])]
    return found


def all_aliases():
    s = set()
    for r in load_config()["reports"]:
        for a in r["aliases"] + [r["company"].lower()]:
            s.update(a.split())
    return s


def expand(terms):
    out = []
    for t in terms:
        out.extend(SYN_S.get(t, [t]))
    return out


def retrieve(question: str, k_per_company: int = 4):
    chunks, bm25 = load_index()
    if not chunks:
        return [], [], []
    terms = content_terms(question, all_aliases())
    query = expand(terms)
    scores = bm25.get_scores(query) if query else [0.0] * len(chunks)
    companies = detect_companies(question) or sorted({c["company"] for c in chunks})
    hits = []
    for comp in companies:
        ranked = sorted((i for i, c in enumerate(chunks) if c["company"] == comp),
                        key=lambda i: scores[i], reverse=True)[:k_per_company]
        for i in ranked:
            if scores[i] > 0:
                hits.append({**chunks[i], "score": float(scores[i])})
    hits.sort(key=lambda h: h["score"], reverse=True)
    return hits, terms, companies


def coverage(terms, text: str) -> float:
    """Fraction of query content terms (or a synonym) present in text."""
    if not terms:
        return 0.0
    toks = set(tokenize(text))
    hit = sum(1 for t in terms if any(s in toks for s in SYN_S.get(t, [t])))
    return hit / len(terms)


SYN_S = _norm_syn()
