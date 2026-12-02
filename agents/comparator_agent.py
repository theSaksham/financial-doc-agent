import ollama
from config import OLLAMA_MODEL
from tools.numerical_comparator import compare_kpis, format_large_number
from tools.vector_store import query_collection

SYSTEM_PROMPT = (
    "You are a professional financial analyst assistant. "
    "Answer questions about SEC filings using ONLY the structured KPI data and document excerpts provided below. "
    "Treat the KPI table as the authoritative numerical source. "
    "Be concise, factual, and professional. "
    "Cite specific numbers from the KPI table when answering quantitative questions. "
    "If the data is missing or insufficient to answer, say so clearly."
)


def _fmt_kpis(kpis, label):
    if not kpis:
        return f"[No KPI data available for {label}]\n"

    currency = kpis.get("currency", "USD")
    rows = [
        ("Revenue", kpis.get("revenue"), lambda v: format_large_number(v, currency)),
        ("Net Income", kpis.get("net_income"), lambda v: format_large_number(v, currency)),
        ("EPS (Diluted)", kpis.get("eps_diluted"), lambda v: f"${v:.2f}"),
        ("Operating Income", kpis.get("operating_income"), lambda v: format_large_number(v, currency)),
        ("Operating Margin", kpis.get("operating_margin"), lambda v: f"{v:.1%}"),
    ]
    lines = [f"-- {label} --"]
    for name, val, fmt in rows:
        lines.append(f"  {name}: {fmt(val) if val is not None else 'N/A'}")
    return "\n".join(lines) + "\n"


def _build_prompt(question, kpis_a, label_a, kpis_b=None, label_b=None, context_a=None, context_b=None, comparison=None):
    kpi_block = _fmt_kpis(kpis_a, label_a)
    if kpis_b and label_b:
        kpi_block += "\n" + _fmt_kpis(kpis_b, label_b)
    if comparison:
        kpi_block += "\n" + comparison["summary_text"] + "\n"

    ctx_block = ""
    if context_a:
        ctx_block += f"\n--- Document Excerpts: {label_a} ---\n" + "\n[...]\n".join(context_a[:3])
    if context_b:
        ctx_block += f"\n\n--- Document Excerpts: {label_b} ---\n" + "\n[...]\n".join(context_b[:3])

    user = f"""STRUCTURED KPI DATA (source: SEC EDGAR XBRL, authoritative):

{kpi_block}
{ctx_block}

QUESTION: {question}

Answer using the data above. Ground every numerical claim in the KPI table."""
    return SYSTEM_PROMPT, user


def run_comparator(state):
    log = []

    if state.get("error") and not state.get("kpis_a"):
        return {"comparison": None, "final_answer": f"Agent stopped due to ingestion error: {state['error']}", "log": [f"Comparator skipped, upstream error: {state['error']}"]}

    question = state.get("question", "Summarise the key financial metrics.")
    kpis_a = state.get("kpis_a")
    kpis_b = state.get("kpis_b")
    collection_a = state.get("collection_a")
    collection_b = state.get("collection_b")

    label_a = f"{state['ticker_a']} {state['form_type_a']} FY{state['fiscal_year_a']}"
    label_b = f"{state['ticker_b']} {state['form_type_b']} FY{state['fiscal_year_b']}" if state.get("ticker_b") else None

    context_a = []
    if collection_a:
        print(f"[COMPARATOR] Querying '{collection_a}'")
        context_a = query_collection(collection_a, question)
        log.append(f"Retrieved {len(context_a)} chunks from {collection_a}")

    context_b = []
    if collection_b:
        print(f"[COMPARATOR] Querying '{collection_b}'")
        context_b = query_collection(collection_b, question)
        log.append(f"Retrieved {len(context_b)} chunks from {collection_b}")

    comparison = None
    if kpis_a and kpis_b and label_b:
        print("[COMPARATOR] Computing numerical comparison")
        comparison = compare_kpis(kpis_a, kpis_b, label_a, label_b)
        log.append("Comparison table built")

    system, user = _build_prompt(question, kpis_a, label_a, kpis_b, label_b, context_a, context_b, comparison)

    print(f"[COMPARATOR] Calling {OLLAMA_MODEL}")
    try:
        resp = ollama.chat(model=OLLAMA_MODEL, messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        answer = resp["message"]["content"]
    except Exception as exc:
        fallback = _fmt_kpis(kpis_a, label_a)
        if kpis_b:
            fallback += _fmt_kpis(kpis_b, label_b)
        answer = f"[LLM unavailable: {exc}]\n\nKPI data (XBRL):\n{fallback}"

    log.append(f"Answer generated ({len(answer)} chars)")
    print(f"[COMPARATOR] Done ({len(answer)} chars)")
    return {"comparison": comparison, "final_answer": answer, "log": log}
