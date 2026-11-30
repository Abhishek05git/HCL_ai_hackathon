"""Ingest annual-report PDFs -> page-level chunks (index/chunks.jsonl).

Every chunk keeps company, report title, fiscal year and the PDF page number,
so every downstream answer/chart value can be traced to a page.

Usage:  python -m src.ingest
"""
import json
import re
import sys
from pathlib import Path

import pymupdf as fitz

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "data" / "reports.json"
REPORT_DIR = ROOT / "data" / "reports"
INDEX_DIR = ROOT / "index"
CHUNKS = INDEX_DIR / "chunks.jsonl"

CHUNK_CHARS = 1200
OVERLAP = 200
MIN_CHARS_PER_PAGE = 30  # below this a page is probably a scan / image


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def clean(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r"-\n(\w)", r"\1", text)          # de-hyphenate line breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def page_text(page) -> str:
    # "blocks" + sort keeps multi-column layouts in reading order much better
    blocks = page.get_text("blocks", sort=True)
    return clean("\n".join(b[4] for b in blocks if b[6] == 0))


def split(text: str):
    if len(text) <= CHUNK_CHARS:
        return [text]
    out, start = [], 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text):  # try to break on sentence/line boundary
            cut = max(text.rfind(". ", start, end), text.rfind("\n", start, end))
            if cut > start + CHUNK_CHARS // 2:
                end = cut + 1
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = end - OVERLAP
    return out


def ingest():
    cfg = load_config()
    INDEX_DIR.mkdir(exist_ok=True)
    n_chunks, report_stats = 0, []
    with CHUNKS.open("w", encoding="utf-8") as f:
        for rep in cfg["reports"]:
            path = REPORT_DIR / rep["file"]
            if not path.exists():
                print(f"[WARN] missing {path} - skipping {rep['company']}")
                continue
            doc = fitz.open(path)
            empty = 0
            for i, page in enumerate(doc):
                txt = page_text(page)
                if len(txt) < MIN_CHARS_PER_PAGE:
                    empty += 1
                    continue
                label = page.get_label() or ""
                for j, piece in enumerate(split(txt)):
                    rec = {
                        "id": f"{rep['company']}-p{i + 1}-c{j}",
                        "company": rep["company"],
                        "title": rep["title"],
                        "fy": rep["fy"],
                        "page": i + 1,            # PDF page index (1-based)
                        "printed_page": label,    # printed page label if PDF has one
                        "text": piece,
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n_chunks += 1
            report_stats.append((rep["company"], len(doc), empty))
            if len(doc) and empty / len(doc) > 0.3:
                print(f"[WARN] {rep['company']}: {empty}/{len(doc)} pages have no text "
                      f"- likely scanned. Brief says: pick another company instead of OCR.")
    for c, pages, empty in report_stats:
        print(f"{c:10s} pages={pages:4d} empty/scanned={empty}")
    print(f"Wrote {n_chunks} chunks -> {CHUNKS}")
    return n_chunks


if __name__ == "__main__":
    sys.exit(0 if ingest() else 1)
