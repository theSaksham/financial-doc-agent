import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import QA_PAIRS_PATH
from tools.kpi_store import list_all_kpis

TEMPLATES = {
    "revenue": [
        "What was {ticker}'s total revenue in {form_type} {fiscal_year}?",
        "How much revenue did {ticker} report for fiscal year {fiscal_year}?",
        "What were {ticker}'s total sales in FY{fiscal_year}?",
        "How large was {ticker}'s top line in {form_type} {fiscal_year}?",
    ],
    "net_income": [
        "What was {ticker}'s net income in {form_type} {fiscal_year}?",
        "How much profit did {ticker} report in FY{fiscal_year}?",
        "What was {ticker}'s bottom-line profit in {form_type} {fiscal_year}?",
        "What did {ticker} earn after tax in FY{fiscal_year}?",
    ],
    "eps_diluted": [
        "What was {ticker}'s diluted EPS in {form_type} {fiscal_year}?",
        "What were {ticker}'s diluted earnings per share in FY{fiscal_year}?",
        "How much did {ticker} earn per diluted share in {form_type} {fiscal_year}?",
    ],
    "operating_income": [
        "What was {ticker}'s operating income in {form_type} {fiscal_year}?",
        "How much operating profit did {ticker} earn in FY{fiscal_year}?",
        "What was {ticker}'s income from operations in {form_type} {fiscal_year}?",
    ],
    "operating_margin": [
        "What was {ticker}'s operating margin in {form_type} {fiscal_year}?",
        "What percentage of revenue did {ticker} convert to operating income in FY{fiscal_year}?",
        "How profitable was {ticker}'s core operations in {form_type} {fiscal_year}?",
    ],
}

def _raw_to_str(kpi_key, value):
    if kpi_key == "eps_diluted":
        return f"{value:.4f}"
    if kpi_key == "operating_margin":
        return f"{value:.6f}"
    return str(value)

def generate_qa_pairs(max_per_kpi=25):
    records = list_all_kpis()
    if not records:
        print("[EVAL] No records in kpi.db. Ingest at least one filing first")
        return []

    pairs = []
    counts = {k: 0 for k in TEMPLATES}

    for rec in records:
        for kpi_key, templates in TEMPLATES.items():
            value = rec.get(kpi_key)
            if value is None:
                continue
            for template in templates:
                if counts[kpi_key] >= max_per_kpi:
                    break
                question = template.format(ticker=rec["ticker"], form_type=rec["form_type"], fiscal_year=rec["fiscal_year"])
                pairs.append({"question": question, "expected_raw": value, "expected_str": _raw_to_str(kpi_key, value), "kpi_key": kpi_key, "ticker": rec["ticker"], "form_type": rec["form_type"], "fiscal_year": rec["fiscal_year"], "currency": rec.get("currency", "USD")})
                counts[kpi_key] += 1

    QA_PAIRS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(QA_PAIRS_PATH, "w") as f:
        json.dump(pairs, f, indent=2)

    print(f"[EVAL] Generated {len(pairs)} Q&A pairs -> {QA_PAIRS_PATH}")
    for k, v in counts.items():
        print(f"{k:<22}: {v} pairs")
    return pairs


if __name__ == "__main__":
    generate_qa_pairs()
