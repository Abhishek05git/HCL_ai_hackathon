"""Streamlit UI.  Run:  streamlit run app.py"""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.ingest import CHUNKS, load_config
from src.metrics import CANDIDATES_CSV, comparability_notes, load_metrics
from src.qa import answer

st.set_page_config(page_title="IT Annual Report Comparator", layout="wide")
cfg = load_config()
st.title("Annual Report Comparator — " + ", ".join(r["company"] for r in cfg["reports"]))
st.caption("Every number and answer comes only from the annual-report PDFs, with page citations.")

if not CHUNKS.exists():
    st.error("No index yet. Run `python -m src.ingest` first.")
    st.stop()

tab_chart, tab_qa, tab_cand, tab_src = st.tabs(
    ["📊 R1 Comparison chart", "💬 R2 Ask the reports", "🔎 Metric candidates", "📚 Source register"])

with tab_chart:
    rows = load_metrics()
    if not rows:
        st.warning("data/metrics.csv has no verified rows. Use the 'Metric candidates' tab, "
                   "verify a value on its page, and add it with verified=yes.")
    else:
        df = pd.DataFrame(rows)
        df["value"] = df["value"].astype(float)
        metric = st.selectbox("Metric", sorted(df["metric"].unique()))
        d = df[df["metric"] == metric].copy()
        d["source"] = d.apply(lambda r: f"{r['company']} AR {r['fy']}, PDF p.{r['page']}", axis=1)
        unit = " / ".join(sorted(d["unit"].unique()))
        fig = px.bar(d, x="company", y="value", color="fy", barmode="group", text="value",
                     hover_data={"source": True, "basis": True, "note": True},
                     title=f"{metric} ({unit})", labels={"value": f"{metric} ({unit})"})
        fig.update_traces(texttemplate="%{text:,.1f}", textposition="outside")
        st.plotly_chart(fig, width="stretch")
        st.markdown("**Values and their sources**")
        st.dataframe(d[["company", "fy", "value", "unit", "basis", "page", "note"]], hide_index=True)
        notes = comparability_notes(d.to_dict("records"))
        if notes:
            for n in notes:
                st.warning("Comparability: " + n)
        else:
            st.success("Same fiscal year, unit and basis for all companies on this metric.")

        # ---- Bonus: all metrics side by side, each cell carries its page ----
        st.markdown("### All verified metrics (value · PDF page)")
        df["cell"] = df.apply(lambda r: f"{r['value']:,.1f} {r['unit']} · p.{r['page']}", axis=1)
        st.dataframe(df.pivot_table(index="metric", columns="company", values="cell", aggfunc="first"),
                     width="stretch")

        # ---- Bonus: derived metric, both inputs cited ----
        rev = df[(df.metric == "Revenue") & (df.unit == "crore")].set_index("company")
        hc = df[df.metric == "Headcount"].set_index("company")
        common = rev.index.intersection(hc.index)
        if len(common):
            der = pd.DataFrame({
                "company": common,
                "revenue_per_employee_lakh": [rev.loc[c, "value"] * 100 / hc.loc[c, "value"] for c in common],
                "computed_from": [f"Revenue p.{rev.loc[c, 'page']} ÷ Headcount p.{hc.loc[c, 'page']}" for c in common],
            })
            st.markdown("### Derived: revenue per employee (₹ lakh)")
            st.plotly_chart(px.bar(der, x="company", y="revenue_per_employee_lakh", text_auto=".1f",
                                   hover_data=["computed_from"]), width="stretch")
            st.caption("Computed by us from two cited report values — not a figure stated in the reports.")

with tab_qa:
    examples = ["What was the attrition rate of each company?",
                "How many employees did Infosys have?",
                "What does HCLTech say about generative AI investments?",
                "What will TCS share price be next year?",
                "How many offices does Infosys have on Mars?"]
    ex = st.selectbox("Examples (3 answerable, 2 not)", [""] + examples)
    q = st.text_input("Your question", value=ex)
    if q:
        with st.spinner("Searching the reports…"):
            r = answer(q)
        if r["found"]:
            st.success(f"Answer ({r['mode']})")
            st.markdown(r["answer"])
            st.markdown("**Citations**")
            for c in r["citations"]:
                st.markdown(f"- {c['label']}")
        else:
            st.error(r["answer"])
            st.caption(f"Reason: {r['reason']}")
        if r.get("llm_error"):
            st.caption("LLM error, used extractive fallback: " + r["llm_error"])
        with st.expander("Retrieved evidence (for judges)"):
            for e in r["evidence"]:
                st.markdown(f"**{e['label']}** · score {e['score']}")
                st.text(e["text"][:800])

with tab_cand:
    if CANDIDATES_CSV.exists():
        cdf = pd.read_csv(CANDIDATES_CSV)
        m = st.selectbox("Metric ", sorted(cdf["metric"].unique()))
        st.dataframe(cdf[cdf["metric"] == m], hide_index=True, width="stretch")
        st.caption("Open the PDF on that page, confirm, then copy the row into data/metrics.csv with verified=yes.")
    else:
        st.info("Run `python -m src.metrics --find` to generate candidates.")

with tab_src:
    st.dataframe(pd.DataFrame(cfg["reports"])[["company", "title", "fy", "url", "downloaded", "file"]],
                 hide_index=True, width="stretch")
