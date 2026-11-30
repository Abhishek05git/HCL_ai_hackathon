"""Streamlit UI.  Run:  streamlit run app.py"""
import html
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from src.ingest import CHUNKS, load_config
from src.metrics import CANDIDATES_CSV, comparability_notes, load_metrics
from src.qa import answer
from src.retriever import load_index

st.set_page_config(page_title="IT annual report comparison", layout="wide")

# ---------------------------------------------------------------- look & feel
INK, MUTED, RULE = "#1A2233", "#5B6577", "#D9DEE7"
COMPANY_COLORS = {"TCS": "#1A2233", "Infosys": "#3E7CB1", "HCLTech": "#C77D0A"}
FY_COLORS = ["#1A2233", "#3E7CB1", "#C77D0A", "#6B8F71"]
FONT = "'Source Sans 3', 'Segoe UI', system-ui, sans-serif"
SERIF = "'Source Serif 4', Georgia, 'Times New Roman', serif"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;500;600&family=Source+Serif+4:wght@500;600&display=swap');

html, body, .stApp, .stApp p, .stApp label, .stApp li, .stApp button, .stApp input,
.stApp textarea, .stApp td, .stApp th, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ font-family: {FONT}; }}
.block-container {{ max-width: 1040px; padding-top: 2.2rem; padding-bottom: 4rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}

.hero {{ background: #17233B; color: #fff; border-top: 4px solid #E8B93C; border-radius: 4px;
  padding: 2rem 2.2rem 1.6rem 2.2rem; margin: 0 0 1.8rem 0; }}
.hero-title {{ font-family: {SERIF}; font-weight: 600; font-size: 2.5rem; line-height: 1.1;
  letter-spacing: -0.015em; margin: 0 0 .7rem 0; color: #fff; }}
.hero-sub {{ color: #C3CCDD; font-size: 1.05rem; line-height: 1.5; max-width: 60ch; margin: 0; }}
.hero-meta {{ color: #8E9BB5; font-size: .88rem; margin-top: 1.3rem; padding-top: .9rem;
  border-top: 1px solid #2D3B58; font-variant-numeric: tabular-nums; }}

/* ledger: the three companies side by side */
.ledger-wrap {{ overflow-x: auto; margin: .4rem 0 2rem 0; }}
table.ledger {{ width: 100%; border-collapse: collapse; min-width: 640px; background: #fff;
  border: 1px solid {RULE}; border-radius: 4px; }}
table.ledger th.co {{ font-family: {SERIF}; font-size: 1.2rem; font-weight: 600; text-align: left;
  padding: .85rem 1.1rem; color: {INK}; background: #fff; }}
table.ledger th.lm {{ text-align: left; font-weight: 600; color: {INK}; padding: 1.05rem 1.1rem; width: 11rem;
  background: #F1F3F7; border-top: 1px solid {RULE}; }}
table.ledger th.lm small {{ display: block; font-weight: 400; color: {MUTED}; font-size: .8rem; margin-top: .1rem; }}
table.ledger td {{ padding: 1.05rem 1.1rem; border-top: 1px solid {RULE}; vertical-align: baseline; }}
.lv {{ font-family: {SERIF}; font-size: 1.75rem; font-weight: 600; color: {INK};
  letter-spacing: -0.01em; font-variant-numeric: tabular-nums; }}
.lu {{ color: {MUTED}; font-size: .88rem; margin: 0 .55rem 0 .25rem; }}

/* tabs: plain text, underline on the active one */
button[data-baseweb="tab"] {{ font-size: 1rem; font-weight: 500; padding: .6rem .2rem; margin-right: 1.6rem; }}
div[data-baseweb="tab-list"] {{ gap: 0; border-bottom: 1px solid {RULE}; }}
div[data-baseweb="tab-border"] {{ display: none; }}

h3, h4 {{ font-family: {SERIF}; font-weight: 600; color: {INK}; letter-spacing: -0.005em; }}
.section-note {{ color: {MUTED}; font-size: .92rem; margin: .2rem 0 1rem 0; }}

/* page citation badge: the one accent colour in the app */
.cite {{ display: inline-block; font-size: .78rem; font-weight: 600; font-variant-numeric: tabular-nums;
  color: #6B4700; background: #FFF1CC; border: 1px solid #E8CB85; border-radius: 3px;
  padding: 0 .4rem; line-height: 1.5; white-space: nowrap; }}

/* answer list */
.ans {{ border-top: 1px solid {RULE}; margin-top: .6rem; }}
.ans-row {{ display: grid; grid-template-columns: 7.5rem 1fr auto; gap: 1rem; align-items: baseline;
  padding: .85rem 0; border-bottom: 1px solid {RULE}; }}
.ans-co {{ font-weight: 600; color: {INK}; }}
.ans-txt {{ line-height: 1.5; max-width: 68ch; }}
.ans-plain {{ line-height: 1.55; max-width: 68ch; padding: .85rem 0; border-bottom: 1px solid {RULE}; }}
.src-list {{ color: {MUTED}; font-size: .88rem; margin-top: .9rem; line-height: 1.7; }}

/* refusal: quiet panel, not an error banner */
.nf {{ border-left: 3px solid {MUTED}; background: #EDEFF3; padding: .9rem 1.1rem; margin-top: .6rem; }}
.nf-title {{ font-weight: 600; color: {INK}; }}
.nf-why {{ color: {MUTED}; font-size: .92rem; margin-top: .25rem; }}

.ok-line {{ color: {MUTED}; font-size: .9rem; margin: .4rem 0 1rem 0; }}
.group-label {{ color: {MUTED}; font-size: .88rem; margin: .9rem 0 .35rem 0; }}

@media (max-width: 640px) {{
  .ans-row {{ grid-template-columns: 1fr; gap: .2rem; }}
  .hero {{ padding: 1.5rem 1.3rem 1.2rem 1.3rem; }}
  .hero-title {{ font-size: 1.9rem; }}
}}
</style>
""", unsafe_allow_html=True)


def cite_badge(page) -> str:
    return f'<span class="cite">p.{html.escape(str(page))}</span>'


def style_fig(fig, height=360):
    fig.update_layout(
        height=height, showlegend=False, margin=dict(l=8, r=8, t=24, b=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=14, color=INK), bargap=0.5,
        xaxis=dict(title=None, showline=True, linecolor=INK, ticks="", tickfont=dict(size=15)),
        yaxis=dict(gridcolor="#E3E7EE", zeroline=False, ticks="", rangemode="tozero"),
        hoverlabel=dict(font_family=FONT, bgcolor="white", bordercolor=RULE),
    )
    fig.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=14, color=INK))
    return fig


# ---------------------------------------------------------------- header
cfg = load_config()
companies = [r["company"] for r in cfg["reports"]]


def indian(n: float) -> str:
    """1234567 -> 12,34,567 (lakh/crore grouping)."""
    s_ = str(int(round(n)))
    if len(s_) <= 3:
        return s_
    head, tail, groups = s_[:-3], s_[-3:], []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def fmt_value(v: float, unit: str) -> tuple[str, str]:
    if unit == "%":
        return f"{v:,.1f}%", ""
    if unit == "crore":
        return f"₹{indian(v)}", "crore"
    if unit == "count":
        return indian(v), "employees"
    return f"{v:,.1f}", unit


def ledger_html(df_: pd.DataFrame) -> str:
    order = [m for m in ["Revenue", "Operating margin", "Headcount", "Attrition"] if m in set(df_["metric"])]
    order += sorted(set(df_["metric"]) - set(order))
    cos = [c for c in companies if c in set(df_["company"])]
    head = "".join(f'<th class="co" style="border-top:4px solid {COMPANY_COLORS.get(c, INK)}">{html.escape(c)}</th>'
                   for c in cos)
    body = ""
    for m in order:
        basis = df_[df_["metric"] == m]["basis"].iloc[0]
        cells = ""
        for c in cos:
            r = df_[(df_["metric"] == m) & (df_["company"] == c)]
            if r.empty:
                cells += '<td class="lu">&mdash;</td>'
                continue
            r = r.iloc[0]
            val, unit = fmt_value(float(r["value"]), r["unit"])
            cells += (f'<td><span class="lv">{html.escape(val)}</span>'
                      f'<span class="lu">{html.escape(unit)}</span>{cite_badge(r["page"])}</td>')
        body += f'<tr><th class="lm">{html.escape(m)}<small>{html.escape(str(basis))}</small></th>{cells}</tr>'
    return (f'<div class="ledger-wrap"><table class="ledger"><thead><tr><th></th>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


chunks_, _ = load_index() if CHUNKS.exists() else ([], None)
n_pages = len({(c["company"], c["page"]) for c in chunks_})
st.markdown(
    f'<div class="hero"><div class="hero-title">IT annual report comparison</div>'
    f'<p class="hero-sub">{html.escape(", ".join(companies[:-1]))} and {html.escape(companies[-1])}, '
    f'side by side. Every figure and every answer comes from the report PDFs and cites its page.</p>'
    f'<div class="hero-meta">{len(companies)} reports &middot; {n_pages} pages indexed &middot; '
    f'{html.escape(cfg.get("fiscal_year", ""))}</div></div>', unsafe_allow_html=True)

if not CHUNKS.exists():
    st.error("No index yet. Run `python -m src.ingest` first.")
    st.stop()

tab_chart, tab_qa, tab_cand, tab_src = st.tabs(
    ["Compare companies", "Ask the reports", "Candidate values", "Sources"])

# ---------------------------------------------------------------- R1 chart
with tab_chart:
    rows = load_metrics()
    if not rows:
        st.warning("data/metrics.csv has no verified rows. Use the 'Candidate values' tab, "
                   "verify a value on its page, and add it with verified=yes.")
    else:
        df = pd.DataFrame(rows)
        df["value"] = df["value"].astype(float)
        st.markdown("### At a glance")
        st.markdown('<div class="section-note">Verified values for each company, with the PDF page they were read from.</div>',
                    unsafe_allow_html=True)
        st.markdown(ledger_html(df), unsafe_allow_html=True)
        st.markdown("### Compare one metric")
        metric = st.radio("Metric", sorted(df["metric"].unique()), horizontal=True,
                          label_visibility="collapsed")
        d = df[df["metric"] == metric].copy()
        d["source"] = d.apply(lambda r: f"{r['company']} AR {r['fy']}, PDF p.{r['page']}", axis=1)
        d["label"] = d.apply(lambda r: f"{r['value']:,.1f}  (p.{r['page']})", axis=1)
        unit = " / ".join(sorted(d["unit"].unique()))
        multi_fy = d["fy"].nunique() > 1

        st.markdown(f'<div class="section-note">{html.escape(unit)} &middot; '
                    f'{html.escape(" / ".join(sorted(d["fy"].unique())))} &middot; '
                    f'page numbers are PDF page indexes</div>', unsafe_allow_html=True)

        if multi_fy:
            fig = px.bar(d, x="company", y="value", color="fy", barmode="group", text="label",
                         color_discrete_sequence=FY_COLORS,
                         custom_data=["source", "basis", "note"])
        else:
            fig = px.bar(d, x="company", y="value", color="company", text="label",
                         color_discrete_map=COMPANY_COLORS, custom_data=["source", "basis", "note"])
        fig.update_traces(hovertemplate="<b>%{x}</b><br>%{y:,.1f} " + unit +
                          "<br>%{customdata[0]}<br>Basis: %{customdata[1]}<extra></extra>")
        style_fig(fig)
        fig.update_layout(showlegend=multi_fy, legend=dict(title=None, orientation="h", y=1.12))
        fig.update_yaxes(title=None)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

        notes = comparability_notes(d.to_dict("records"))
        if notes:
            for n in notes:
                st.warning("Comparability: " + n)
        else:
            st.markdown('<div class="ok-line">Same fiscal year, unit and basis for all companies on this metric.</div>',
                        unsafe_allow_html=True)

        st.markdown("#### Values and their sources")
        st.dataframe(d[["company", "fy", "value", "unit", "basis", "page", "note"]], hide_index=True)

        # ---- derived metric, both inputs cited ----
        rev = df[(df.metric == "Revenue") & (df.unit == "crore")].set_index("company")
        hc = df[df.metric == "Headcount"].set_index("company")
        common = rev.index.intersection(hc.index)
        if len(common):
            der = pd.DataFrame({
                "company": common,
                "revenue_per_employee_lakh": [rev.loc[c, "value"] * 100 / hc.loc[c, "value"] for c in common],
                "computed_from": [f"Revenue p.{rev.loc[c, 'page']} ÷ Headcount p.{hc.loc[c, 'page']}" for c in common],
            })
            st.markdown("#### Revenue per employee (₹ lakh)")
            st.markdown('<div class="section-note">Computed by us from two cited report values. '
                        'Not a figure stated in the reports.</div>', unsafe_allow_html=True)
            f2 = px.bar(der, x="company", y="revenue_per_employee_lakh", color="company",
                        color_discrete_map=COMPANY_COLORS, text_auto=".1f", hover_data=["computed_from"])
            style_fig(f2, height=300)
            f2.update_yaxes(title=None)
            st.plotly_chart(f2, width="stretch", config={"displayModeBar": False})

# ---------------------------------------------------------------- R2 Q&A
EXAMPLES_OK = ["What was the attrition rate of each company?",
               "How many employees did Infosys have?",
               "What does HCLTech say about generative AI investments?"]
EXAMPLES_NO = ["What will TCS share price be next year?",
               "How many offices does Infosys have on Mars?"]
ROW_RE = re.compile(r'^-\s*\[(.+?),\s*p\.(\d+)\]\s*"(.*)"\s*$')


def _set_q(text):
    st.session_state["q"] = text


with tab_qa:
    st.markdown("### Ask the reports")
    st.markdown('<div class="section-note">Answers come only from the three reports. '
                'If the reports do not say, the answer is "Not found".</div>', unsafe_allow_html=True)
    st.text_input("Your question", key="q", placeholder="e.g. What was the attrition rate of each company?",
                  label_visibility="collapsed")

    st.markdown('<div class="group-label">Questions the reports can answer</div>', unsafe_allow_html=True)
    cols = st.columns(len(EXAMPLES_OK))
    for i, (col, ex) in enumerate(zip(cols, EXAMPLES_OK)):
        col.button(ex, key=f"ok{i}", on_click=_set_q, args=(ex,), width="stretch")
    st.markdown('<div class="group-label">Questions it should refuse</div>', unsafe_allow_html=True)
    cols = st.columns(len(EXAMPLES_NO))
    for i, (col, ex) in enumerate(zip(cols, EXAMPLES_NO)):
        col.button(ex, key=f"no{i}", on_click=_set_q, args=(ex,), width="stretch")

    q = st.session_state.get("q", "")
    if q:
        with st.spinner("Searching the reports…"):
            r = answer(q)
        if r["found"]:
            lines = [ln for ln in r["answer"].splitlines() if ln.strip()]
            parsed = [ROW_RE.match(ln) for ln in lines]
            if lines and all(parsed):
                body = "".join(
                    f'<div class="ans-row"><span class="ans-co">{html.escape(m.group(1))}</span>'
                    f'<span class="ans-txt">{html.escape(m.group(3))}</span>{cite_badge(m.group(2))}</div>'
                    for m in parsed)
                st.markdown(f'<div class="ans">{body}</div>', unsafe_allow_html=True)
            else:   # LLM-written answer: show the text, then its page badges
                badges = " ".join(f"{html.escape(c['company'])} {cite_badge(c['page'])}" for c in r["citations"])
                st.markdown(f'<div class="ans"><div class="ans-plain">{html.escape(r["answer"])}'
                            f'<div style="margin-top:.5rem">{badges}</div></div></div>', unsafe_allow_html=True)
            srcs = "<br>".join(html.escape(c["label"].replace(" | ", ", ")) for c in r["citations"])
            st.markdown(f'<div class="src-list">{srcs}<br>Method: {html.escape(r["mode"])}</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="nf"><div class="nf-title">{html.escape(r["answer"])}</div>'
                        f'<div class="nf-why">{html.escape(r.get("reason", ""))}</div></div>',
                        unsafe_allow_html=True)
        if r.get("llm_error"):
            st.caption("LLM error, used extractive fallback: " + r["llm_error"])
        with st.expander("Retrieved evidence"):
            for e in r["evidence"]:
                st.markdown(f"**{e['label']}** · score {e['score']}")
                st.text(e["text"][:800])

# ---------------------------------------------------------------- candidates
with tab_cand:
    st.markdown("### Candidate values")
    st.markdown('<div class="section-note">Values the scanner found in the PDFs. Open the page, confirm the number, '
                'then copy the row into data/metrics.csv with verified=yes.</div>', unsafe_allow_html=True)
    if CANDIDATES_CSV.exists():
        cdf = pd.read_csv(CANDIDATES_CSV)
        m = st.radio("Candidate metric", sorted(cdf["metric"].unique()), horizontal=True,
                     label_visibility="collapsed")
        st.dataframe(cdf[cdf["metric"] == m], hide_index=True, width="stretch")
    else:
        st.info("No candidates yet. Run `python -m src.metrics --find` in the terminal, then refresh this page.")

# ---------------------------------------------------------------- sources
with tab_src:
    st.markdown("### Sources")
    st.markdown('<div class="section-note">The reports behind every figure and answer.</div>',
                unsafe_allow_html=True)
    st.dataframe(pd.DataFrame(cfg["reports"])[["company", "title", "fy", "url", "downloaded", "file"]],
                 hide_index=True, width="stretch")