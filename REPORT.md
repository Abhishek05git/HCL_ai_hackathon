# REPORT – IT Annual Report Comparator

**1. Approach.** We ingest the FY2024-25 reports of TCS, Infosys and HCLTech page by page, tagging each chunk with company, report and PDF page. Questions go through per-company BM25 retrieval, a refusal gate, then an LLM or extractive answer. The chart plots only human-verified values.

**2. Tools.** Python, PyMuPDF (text extraction), rank_bm25, Streamlit, Plotly and pandas. The optional LLM is any OpenAI-compatible endpoint (Groq llama-3.3-70b by default).

**3. Constraints.** One-day build; 300+ page multi-column reports; LLM access not guaranteed; report-only data.

**4. Assumptions.** PDFs are machine-readable; same fiscal year under Ind AS; consolidated figures. FY/unit/basis mismatches are flagged under the chart. Citations use PDF page numbers.

**5. Top 5 design decisions.**
(a) Page-level chunks, so a citation is always one page.
(b) Retrieval is balanced per company, so comparison questions don't miss a company.
(c) The refusal gate needs ≥60% of the question's terms to be on the evidence pages, and out-of-scope topics (share price, advice) are refused.
(d) LLM output is checked: unknown chunk ids are dropped, and any number that isn't on a cited page means the answer is rejected and we fall back to extractive mode.
(e) Chart values come from human-verified candidates rather than automatic picks, because reports repeat each metric in several forms (standalone/consolidated, INR/USD).

**6. AI-assistant support.** Claude helped write the scaffold. We checked it with `scripts/eval.py`, with mocked LLM responses, and by checking chart values against the PDF pages by hand.

**7. Prior work.** Standard RAG and BM25 (Robertson & Zaragoza); PyMuPDF and rank_bm25 docs. No project code copied.

**8. Failed attempts.** Column mixing with plain extraction; regexes that picked up years and dates as values; sentences cut by line-wraps; an absolute BM25 threshold that over-refused; stem mismatches; an invented LLM number (now blocked). Details are in the README.
