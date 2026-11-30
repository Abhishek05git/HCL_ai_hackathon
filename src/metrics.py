"""R1 metrics: semi-automatic extraction with human verification.

1. `python -m src.metrics --find` scans every page for candidate values per metric
   (revenue, operating margin, headcount, attrition) and writes
   index/metric_candidates.csv with company, page, value, unit and the snippet.
2. A team member checks the snippet on that page and copies the right row into
   data/metrics.csv (verified=yes). The chart ONLY plots data/metrics.csv.

Why not fully automatic? Annual reports repeat a metric in many places
(standalone vs consolidated, INR vs USD, quarterly). Auto-picking would be an
ungrounded guess; a verified row with a page number is traceable.
"""
import csv
import re
import sys
from pathlib import Path

from .ingest import ROOT
from .retriever import load_index

METRICS_CSV = ROOT / "data" / "metrics.csv"
CANDIDATES_CSV = ROOT / "index" / "metric_candidates.csv"

NUM_RE = re.compile(r"(?<![\w,.-])(?:₹|rs\.?|inr|us\$|\$|usd)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(%|crore|cr\b|lakh|million|mn\b|billion|bn\b)?", re.I)
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*$"
KEYWORDS = {
    "Revenue": r"revenue from operations|total revenue|revenues?\b",
    "Operating margin": r"operating margin|ebit margin|operating profit margin",
    "Headcount": r"total (?:employees|headcount|workforce)|headcount|employees",
    "Attrition": r"attrition",
}
PCT_METRICS = {"Operating margin", "Attrition"}
WINDOW = 120


def numbers_after(text, pos):
    """Numbers in the window after a keyword, skipping years, FY labels and dates."""
    win = text[pos:pos + WINDOW]
    for m in NUM_RE.finditer(win):
        raw, unit = m.group(1).replace(",", ""), (m.group(2) or "").lower()
        try:
            v = float(raw)
        except ValueError:
            continue
        before = win[:m.start()]
        if re.search(r"FY\s*$|20\d\d-$", before, re.I):           # FY2024 / 2024-25
            continue
        if not unit and 1990 <= v <= 2035:                          # bare year
            continue
        if not unit and re.search(MONTHS, before, re.I):            # March 31
            continue
        if win[m.end():m.end() + 1] == "-" and not unit:            # 2024-25
            continue
        yield v, unit, pos + m.start(), pos + m.end()


def find_candidates():
    chunks, _ = load_index()
    rows, seen = [], set()
    for c in chunks:
        text = c["text"]
        for metric, kw in KEYWORDS.items():
            for k in re.finditer(kw, text, re.I):
                for v, unit, s0, e0 in numbers_after(text, k.end()):
                    if (metric in PCT_METRICS) != (unit == "%"):
                        continue
                    key = (c["company"], c["page"], metric, v)
                    if key not in seen:
                        seen.add(key)
                        s, e = max(0, k.start() - 40), min(len(text), e0 + 60)
                        rows.append({"company": c["company"], "fy": c["fy"], "metric": metric,
                                     "value": v, "unit": unit or "count", "page": c["page"],
                                     "snippet": " ".join(text[s:e].split())})
                    break  # first valid number after the keyword only
    CANDIDATES_CSV.parent.mkdir(exist_ok=True)
    with CANDIDATES_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["company", "fy", "metric", "value", "unit", "page", "snippet"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} candidates -> {CANDIDATES_CSV}")
    return rows


def load_metrics():
    if not METRICS_CSV.exists():
        return []
    with METRICS_CSV.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("verified", "").lower() == "yes"]


def comparability_notes(rows):
    """List mismatches in FY / unit / basis per metric - shown under the chart."""
    notes = []
    by_metric = {}
    for r in rows:
        by_metric.setdefault(r["metric"], []).append(r)
    for metric, rs in by_metric.items():
        for field in ("fy", "unit", "basis"):
            vals = {r.get(field, "") for r in rs}
            if len(vals) > 1:
                notes.append(f"{metric}: {field} differs across companies -> {sorted(vals)}")
    return notes


if __name__ == "__main__":
    if "--find" in sys.argv:
        find_candidates()
    else:
        for r in load_metrics():
            print(r)
