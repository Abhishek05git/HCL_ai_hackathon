# IT Annual Report Comparator (HCLTech AI Hackathon – Use Case 2)

Compares the annual reports of three NSE-listed IT companies (default: TCS, Infosys, HCLTech, FY2024-25).

- **R1** – comparison chart; every value carries its report + PDF page; FY/unit/basis mismatches are flagged automatically.
- **R2** – a question box that answers **only** from the reports, cites (company, report, page) and returns **"Not found in the reports."** when there is no evidence.

## Run steps

```bash
pip install -r requirements.txt

# 1. Put the 3 annual-report PDFs in data/reports/ (file names must match data/reports.json)
#    (for an offline smoke test: python scripts/make_sample_pdfs.py  -> SYNTHETIC PDFs)
python -m src.ingest                 # PDF -> page chunks (warns if a PDF looks scanned)

# 2. R1 data: find candidate values, verify them on the page, copy into data/metrics.csv (verified=yes)
python -m src.metrics --find         # -> index/metric_candidates.csv

# 3. (optional) LLM mode – any OpenAI-compatible API. Without a key it runs extractive mode.
export LLM_API_KEY=...               # e.g. Groq key
export LLM_BASE_URL=https://api.groq.com/openai/v1
export LLM_MODEL=llama-3.3-70b-versatile

# 4. Check + run
python scripts/eval.py               # 3 answerable + 3 unanswerable questions, citation check
python -m src.qa "What was the attrition rate of each company?"
streamlit run app.py
```

## How it works

| Step | File | What it does |
|---|---|---|
| Ingest | `src/ingest.py` | PyMuPDF block-sorted text per page (multi-column safe), ~1200-char chunks with overlap, each tagged company/report/FY/PDF page/printed page label |
| Retrieve | `src/retriever.py` | BM25 + small synonym map + light stemming; balanced top-k **per company** so comparisons don't miss a company |
| Gate | `src/qa.py` | Refuses if the question is out of scope (share price, advice, news) or if <60% of the question's content words appear in any retrieved page |
| Answer | `src/qa.py` | LLM mode: JSON answer + chunk ids; ids not retrieved are dropped; any number not on a cited page rejects the LLM answer → extractive fallback. Extractive mode: verbatim sentences with citations |
| Chart | `src/metrics.py`, `app.py` | Regex finds candidate values (skips years / "March 31" / FY labels); humans verify; chart plots only `verified=yes` rows from `data/metrics.csv` |

### data/metrics.csv columns
`company, fy, metric, value, unit, basis (consolidated/standalone), page, verified, note`

> The values shipped in `data/metrics.csv` are **SYNTHETIC** (from `make_sample_pdfs.py`). Replace them with verified values from the real reports.

## Bonus features
- **Citation self-check**: an LLM answer whose numbers don't appear on the cited pages is rejected.
- **`scripts/eval.py`** – a regression test for answers and refusals, including checking that each cited page has the cited numbers.
- **All-metrics table** – every cell shows its value and page.
- **Derived metric** – revenue per employee, computed from two cited values and labelled as computed.
- **Comparability warnings** – shows up when FY, unit or basis differ.
- **Scanned-PDF detector** at ingest. **Evidence panel** in the UI so judges can see what was retrieved.

## Source register

| Company | Title | Fiscal year | URL | Download date |
|---|---|---|---|---|
| TCS | TCS Integrated Annual Report 2024-25 | FY2024-25 | _fill exact PDF URL_ (tcs.com/investor-relations or nseindia.com) | _fill_ |
| Infosys | Infosys Integrated Annual Report 2024-25 | FY2024-25 | _fill exact PDF URL_ | _fill_ |
| HCLTech | HCLTech Annual Report 2024-25 | FY2024-25 | _fill exact PDF URL_ | _fill_ |

(The same details live in `data/reports.json` and show in the app's "Source register" tab.)

## Record of failed attempts
1. Plain `page.get_text()` mixed up the columns on two-column pages, so we switched to block extraction with `sort=True`.
2. A first-number-after-keyword regex picked up "2024" from "FY2024-25" and "31" from "March 31" as metric values. We added filters for years, dates and FY labels.
3. The PDF's line-wraps broke sentences in the middle, so extractive answers were cut off. We now join single newlines before splitting sentences.
4. An absolute BM25 score threshold (1.5) refused valid questions on a small corpus. We moved to a term-coverage gate (≥60%) instead.
5. "investments" didn't match "invested", so we added light suffix stemming.
6. In a mock test, the LLM invented a number. We added a check that every number in an answer appears on a cited page.

_(Add your own as they happen; keep the timestamps.)_

## Team contributions
- **Member 1 (Abhishek):** _three sentences: e.g. built ingestion + chunking, tested extraction on all three PDFs, wrote the scanned-PDF check._
- **Member 2 (Ayaz):** _three sentences: retrieval, refusal gate, eval script._
- **Member 3 (Rishi):** _three sentences: metric extraction/verification, chart, REPORT.md._
- **member4(Mohammad

## AI-assistant disclosure
Claude (AI coding assistant) was used to scaffold the code. Every module was run by hand. `scripts/eval.py` and mocked LLM responses (good answer, invented number, fake chunk id, NOT_FOUND) were used to check citation and refusal behaviour, and the chart values were checked by hand against the PDF pages.
