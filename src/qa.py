"""Grounded Q&A: answer ONLY from retrieved report chunks, always cite, refuse otherwise.

Two modes:
  * LLM mode   - if LLM_API_KEY is set (any OpenAI-compatible endpoint: Groq, OpenAI,
                 Ollama, Together...). The LLM must return JSON with chunk ids; ids are
                 validated against what we actually retrieved.
  * Extractive - no key needed (brief Assumption 3 fallback): best matching sentences
                 are returned verbatim with their citations.
Both modes share the same refusal gate.

CLI:  python -m src.qa "What was Infosys attrition in FY25?"
"""
import json
import os
import re
import sys

import requests

from .retriever import coverage, retrieve

NOT_FOUND = "Not found in the reports."
MIN_COVERAGE = 0.6      # >=60% of question content terms must appear in evidence
MIN_SCORE = 0.0         # BM25 floor (corpus-size dependent; coverage is the main gate)

OUT_OF_SCOPE = re.compile(
    r"\b(share price|stock price|target price|should i (buy|sell|invest)|buy or sell|"
    r"predict|forecast the stock|investment advice|news|rumou?r)\b", re.I)


def cite(h):
    pp = f", printed p.{h['printed_page']}" if h.get("printed_page") else ""
    return {"company": h["company"], "report": h["title"], "fy": h["fy"],
            "page": h["page"], "label": f"{h['company']} | {h['title']} | PDF p.{h['page']}{pp}"}


def gate(question, hits, terms):
    """Return (ok, reason, supporting_hits)."""
    if OUT_OF_SCOPE.search(question):
        return False, "out of scope (price prediction / advice / news is not in annual reports)", []
    if not terms:
        return False, "no searchable terms in question", []
    good = [h for h in hits if h["score"] > MIN_SCORE and coverage(terms, h["text"]) >= MIN_COVERAGE]
    if not good:
        best = max((coverage(terms, h["text"]) for h in hits), default=0)
        return False, f"evidence too weak (best term coverage {best:.0%})", []
    return True, "", good


def sentences(text):
    text = re.sub(r"(?<![.:;])\n(?!\n)", " ", text)   # join PDF line-wraps
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z(])|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) > 25]


def extractive_answer(terms, good, max_sents=None):
    max_sents = max_sents or max(3, len({h["company"] for h in good}))
    scored = []
    for h in good[:8]:
        for s in sentences(h["text"]):
            cov = coverage(terms, s)
            has_num = 1 if re.search(r"\d", s) else 0
            if cov > 0:
                scored.append((cov + 0.1 * has_num, s, h))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked, seen_comp, out = [], {}, []
    for sc, s, h in scored:
        # keep answer balanced across companies
        if seen_comp.get(h["company"], 0) >= 2 or (s, h["company"]) in picked:
            continue
        if sc < 0.5:
            continue
        picked.append((s, h["company"]))
        seen_comp[h["company"]] = seen_comp.get(h["company"], 0) + 1
        out.append((s, h))
        if len(out) >= max_sents:
            break
    if not out:
        return None
    if re.search(r"\d", out[0][0]):
        out = [(s, h) for s, h in out if re.search(r"\d", s)]
    text = "\n".join(f"- [{h['company']}, p.{h['page']}] \"{s}\"" for s, h in out)
    cites = {cite(h)["label"]: cite(h) for _, h in out}
    return text, list(cites.values())


def llm_answer(question, good):
    key = os.getenv("LLM_API_KEY")
    base = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    model = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
    ctx = "\n\n".join(f"[{h['id']}] ({h['company']}, {h['title']}, PDF p.{h['page']})\n{h['text']}"
                      for h in good[:10])
    system = ("You answer questions about company annual reports using ONLY the excerpts given. "
              "Never use outside knowledge. If the excerpts do not contain the answer, reply with "
              'exactly {"answer": "NOT_FOUND", "citations": []}. Otherwise reply with JSON '
              '{"answer": "...", "citations": ["<chunk id>", ...]} where every fact in the answer '
              "is supported by a cited chunk id. Keep numbers and units exactly as written.")
    r = requests.post(f"{base}/chat/completions", timeout=60,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "temperature": 0,
                            "response_format": {"type": "json_object"},
                            "messages": [{"role": "system", "content": system},
                                         {"role": "user", "content": f"Excerpts:\n{ctx}\n\nQuestion: {question}"}]})
    r.raise_for_status()
    data = json.loads(r.json()["choices"][0]["message"]["content"])
    by_id = {h["id"]: h for h in good}
    data["answer"] = str(data.get("answer", "NOT_FOUND"))
    ids = [i for i in data.get("citations", []) if i in by_id]   # drop hallucinated ids
    if data.get("answer", "NOT_FOUND").strip().upper().startswith("NOT_FOUND") or not ids:
        return None
    cited_text = " ".join(by_id[i]["text"] for i in ids)
    bad = unverified_numbers(data["answer"], cited_text)
    if bad:  # LLM produced a number that is not on any cited page -> do not trust it
        raise ValueError(f"LLM answer had numbers not in cited pages: {bad}")
    return data["answer"], [cite(by_id[i]) for i in dict.fromkeys(ids)]


def _nums(text):
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def unverified_numbers(answer_text, evidence_text):
    """Numbers in the answer that do not appear in the cited evidence."""
    return sorted(_nums(answer_text) - _nums(evidence_text))


def answer(question: str):
    hits, terms, companies = retrieve(question)
    ok, reason, good = gate(question, hits, terms)
    result = {"question": question, "companies": companies, "terms": terms,
              "evidence": [{**cite(h), "score": round(h["score"], 2), "text": h["text"]} for h in hits[:6]]}
    if not ok:
        return {**result, "found": False, "answer": NOT_FOUND, "reason": reason, "citations": [], "mode": "gate"}
    out, mode = None, "extractive"
    if os.getenv("LLM_API_KEY"):
        try:
            out, mode = llm_answer(question, good), "llm"
        except Exception as e:  # network / quota -> fall back, never guess
            result["llm_error"] = str(e)[:200]
            mode = "extractive (LLM failed)"
    if out is None and mode == "llm":
        return {**result, "found": False, "answer": NOT_FOUND, "reason": "LLM found no support",
                "citations": [], "mode": mode}
    if out is None:
        out = extractive_answer(terms, good)
    if out is None:
        return {**result, "found": False, "answer": NOT_FOUND, "reason": "no supporting sentence",
                "citations": [], "mode": mode}
    text, cites = out
    return {**result, "found": True, "answer": text, "citations": cites, "mode": mode}


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What was the attrition rate?"
    r = answer(q)
    print("Q:", q)
    print("A:", r["answer"], f"  ({r.get('reason', '')})" if not r["found"] else "")
    for c in r["citations"]:
        print("  cite:", c["label"])
