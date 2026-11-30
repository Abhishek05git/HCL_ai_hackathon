# REPORT – IT Annual Report Comparator

**1. Approach.** We ingest the FY2024-25 annual reports of TCS, Infosys and HCLTech page by page, so every chunk keeps its company, report and PDF page. Questions are answered by BM25 retrieval, balanced per company, followed by a refusal gate and either an LLM answer or an extractive one. The chart only plots values that a person has checked on the cited page.

**2. Tools.** Python, PyMuPDF (text extraction), rank_bm25, Streamlit, Plotly and pandas. The optional LLM is any OpenAI-compatible endpoint (Groq llama-3.3-70b by default).

**3. Constraints.** We had one day to build. The reports run to 300+ pages with multi-column layouts and tables. LLM access might not be available, and only data from the reports themselves is allowed.

**4. Assumptions.** The PDFs are machine-readable. All three reports cover the same fiscal year under Ind AS, and we use consolidated figures; any mismatch in FY, unit or basis is flagged under the chart. We cite PDF page numbers, and the printed page label too when the PDF has one.

**5. Top 5 design decisions.**
(a) Page-level chunks, so a citation is always one page.
(b) Retrieval is balanced per company, so comparison questions don't miss a company.
(c) The refusal gate needs ≥60% of the question's terms to be on the evidence pages, and out-of-scope topics (share price, advice) are refused.
(d) LLM output is checked: unknown chunk ids are dropped, and any number that isn't on a cited page means the answer is rejected and we fall back to extractive mode.
(e) Chart values come from human-verified candidates rather than automatic picks, because reports repeat each metric in several forms (standalone/consolidated, INR/USD).

**6. AI-assistant support.** Claude helped write the scaffold. We checked it with `scripts/eval.py`, with mocked LLM responses, and by checking chart values against the PDF pages by hand.

**7. Prior work.** Standard RAG and BM25 (Robertson & Zaragoza), plus the documentation for PyMuPDF and rank_bm25. No project code was copied.

**8. Failed attempts.** Column mixing with plain extraction; regexes that picked up years and dates as values; sentences cut by line-wraps; an absolute BM25 threshold that over-refused; stem mismatches; an invented LLM number (now blocked). Details are in the README.
