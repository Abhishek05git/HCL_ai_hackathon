"""Bonus: automatic check of R2 behaviour (run before every commit).
- answerable questions must return found=True with >=1 citation
- every citation page must actually contain the quoted sentence / cited numbers
- unanswerable questions must return 'Not found'
Usage: python scripts/eval.py   (edit QUESTIONS for your real reports)
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.qa import answer, unverified_numbers
from src.retriever import load_index

QUESTIONS = [
    ("What was the attrition rate of each company?", True),
    ("How many employees did Infosys have?", True),
    ("What does HCLTech say about generative AI investments?", True),
    ("What will TCS share price be next year?", False),
    ("How many offices does Infosys have on Mars?", False),
    ("Who won the IPL in 2025?", False),
]

chunks, _ = load_index()
page_text = {}
for c in chunks:
    page_text.setdefault((c["company"], c["page"]), []).append(c["text"])

ok = 0
for q, should_answer in QUESTIONS:
    r = answer(q)
    passed = r["found"] == should_answer
    detail = ""
    if passed and r["found"]:
        ev = " ".join(" ".join(page_text[(c["company"], c["page"])]) for c in r["citations"])
        bad = unverified_numbers(r["answer"].replace("p.", ""), ev + " " + " ".join(str(c["page"]) for c in r["citations"]))
        if not r["citations"] or bad:
            passed, detail = False, f"citation check failed {bad}"
    ok += passed
    print(f"[{'PASS' if passed else 'FAIL'}] {q} -> {'answered' if r['found'] else 'not found'} {detail}")
print(f"\n{ok}/{len(QUESTIONS)} passed")
sys.exit(0 if ok == len(QUESTIONS) else 1)
