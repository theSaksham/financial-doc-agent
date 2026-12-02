"""
Run with this command after installing requirements - 
streamlit run ui/app.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import pandas as pd
import streamlit as st
from agents.graph import get_app, initial_state
from tools.kpi_store import list_all_kpis
from tools.numerical_comparator import format_large_number

st.set_page_config(page_title="Financial Doc Agent", page_icon="$", layout="wide", initial_sidebar_state="expanded")

with st.sidebar:
    st.title("Financial Doc Agent")
    st.caption("Powered by SEC EDGAR | XBRL | Mistral | LangGraph")
    st.divider()

    st.subheader("Filing A *(required)*")
    ticker_a = st.text_input("Ticker A", value="AAPL", placeholder="e.g. AAPL").upper().strip()
    form_type_a = st.selectbox("Form Type A", ["10-K"])
    fy_a = st.number_input("Fiscal Year A", min_value=2015, max_value=2025, value=2023, step=1)

    st.divider()
    st.subheader("Filing B *(optional - comparison)*")
    enable_b = st.checkbox("Compare with a second filing")

    ticker_b = form_type_b = fy_b = None
    if enable_b:
        ticker_b = st.text_input("Ticker B", value="MSFT", placeholder="e.g. MSFT").upper().strip()
        form_type_b = st.selectbox("Form Type B", ["10-K"])
        fy_b = st.number_input("Fiscal Year B", min_value=2015, max_value=2025, value=2023, step=1)

    st.divider()
    run_btn = st.button("Run Agent", type="primary", use_container_width=True)
    st.caption("First run downloads the filing from EDGAR and embeds it (about 2-5 min). Later runs use the local cache and are near-instant.")

st.title("Financial Document Analysis Agent")
st.markdown("Ask analyst-style questions about SEC 10-K filings. KPIs are extracted from EDGAR XBRL (authoritative); narrative answers are grounded in the actual filing text.")

question = st.text_area(
    "Analyst Question",
    placeholder="e.g.  How did Apple's revenue and operating margin trend in FY2023?\n      Compare Apple and Microsoft's profitability in FY2023.\n      What risks did Apple highlight in their FY2023 10-K?",
    height=90,
)


def _kpi_table(kpis, label, container):
    container.subheader(label)
    if not kpis:
        container.warning(f"No KPI data available for {label}.")
        return
    currency = kpis.get("currency", "USD")
    rows = {
        "Revenue": format_large_number(kpis.get("revenue"), currency),
        "Net Income": format_large_number(kpis.get("net_income"), currency),
        "EPS (Diluted)": f"${kpis['eps_diluted']:.2f}" if kpis.get("eps_diluted") is not None else "N/A",
        "Operating Income": format_large_number(kpis.get("operating_income"), currency),
        "Operating Margin": f"{kpis['operating_margin']:.1%}" if kpis.get("operating_margin") is not None else "N/A",
    }
    container.dataframe(pd.DataFrame(rows.items(), columns=["Metric", "Value"]), hide_index=True, use_container_width=True)


if run_btn:
    if not ticker_a:
        st.error("Enter a ticker for Filing A.")
    elif not question.strip():
        st.error("Enter a question.")
    else:
        label_a = f"{ticker_a} {form_type_a} FY{int(fy_a)}"
        label_b = f"{ticker_b} {form_type_b} FY{int(fy_b)}" if enable_b and ticker_b else None
        spinner_msg = f"Analysing {label_a}" + (f" vs {label_b}" if label_b else "") + "..."

        with st.spinner(spinner_msg):
            state = initial_state(ticker_a, form_type_a, int(fy_a), question.strip(), ticker_b if label_b else None, form_type_b if label_b else None, int(fy_b) if label_b else None)
            try:
                result = get_app().invoke(state)
            except Exception as exc:
                st.error(f"Agent error: {exc}")
                st.stop()

        if label_b:
            col1, col2 = st.columns(2)
            _kpi_table(result.get("kpis_a"), label_a, col1)
            _kpi_table(result.get("kpis_b"), label_b, col2)
        else:
            _kpi_table(result.get("kpis_a"), label_a, st)

        cmp = result.get("comparison")
        if cmp:
            st.divider()
            st.subheader("Side-by-Side Comparison")
            rows_data = []
            for row in cmp["rows"]:
                metric = row["metric"].replace("_", " ").title().replace("Eps Diluted", "EPS (Diluted)")
                rows_data.append({"Metric": metric, cmp["label_a"]: row["value_a_fmt"], cmp["label_b"]: row["value_b_fmt"], "Delta (A to B)": row["delta_fmt"], "% Change": row["pct_change_fmt"]})
            st.dataframe(pd.DataFrame(rows_data), hide_index=True, use_container_width=True)

        st.divider()
        st.subheader("Analyst Answer")
        if result.get("error") and not result.get("final_answer"):
            st.error(result["error"])
        elif result.get("final_answer"):
            st.markdown(result["final_answer"].replace("$", "\\$"))
        else:
            st.warning("No answer generated.")

        with st.expander("Agent Log", expanded=False):
            for line in result.get("log", []):
                st.text(line)

st.divider()
st.subheader("Ingested Filings Database")

try:
    all_kpis = list_all_kpis()
    if all_kpis:
        df = pd.DataFrame(all_kpis)
        for col in ["revenue", "net_income", "operating_income"]:
            df[col] = df[col].apply(lambda x: format_large_number(x) if pd.notna(x) else "N/A")
        df["eps_diluted"] = df["eps_diluted"].apply(lambda x: f"${x:.2f}" if pd.notna(x) else "N/A")
        df["operating_margin"] = df["operating_margin"].apply(lambda x: f"{x:.1%}" if pd.notna(x) else "N/A")
        columns = ["ticker", "form_type", "fiscal_year", "revenue", "net_income", "eps_diluted", "operating_margin", "filing_date", "report_date"]
        st.dataframe(df[columns], hide_index=True, use_container_width=True)
    else:
        st.info("No filings ingested yet. Use the sidebar to run the agent.")
except Exception:
    st.info("Database not initialised yet. Run the agent on a filing first.")