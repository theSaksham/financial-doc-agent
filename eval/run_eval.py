import argparse
import json
import re
import sys
import time
from pathlib import Path

import ollama

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import EVAL_TOLERANCE, OLLAMA_MODEL, QA_PAIRS_PATH, RESULTS_DIR
from tools.kpi_store import get_kpis
from tools.numerical_comparator import format_large_number

UNIT_SCALES = [(r"(?:trillion|T)\b", 1e12), (r"(?:billion|B)\b", 1e9), (r"(?:million|M)\b", 1e6)]
DOLLAR_PATTERN = r"\$\s*(\d+(?:\.\d+)?)"
DECIMAL_PATTERN = r"\b(\d+\.\d{2,})\b"
RAW_PATTERN = r"\b(\d{4,}(?:\.\d+)?)\b"
EVAL_OPTIONS = {"temperature": 0, "seed": 0}


def _extract_number(text):
    t = text.replace(",", "")
    for unit, scale in UNIT_SCALES:
        m = re.search(r"\$?\s*(\d+(?:\.\d+)?)\s*" + unit, t, re.I)
        if m:
            return float(m.group(1)) * scale

    m = re.search(r"(\d+(?:\.\d+)?)\s*%", t)
    if m:
        return float(m.group(1)) / 100.0

    for pattern in (DOLLAR_PATTERN, DECIMAL_PATTERN):
        m = re.search(pattern, t)
        if m:
            return float(m.group(1))

    for m in re.finditer(RAW_PATTERN, t):
        value = float(m.group(1))
        if not 1900 <= value <= 2100:
            return value
    return None


def _match(predicted, expected, tol=EVAL_TOLERANCE):
    if predicted is None:
        return False
    if expected == 0:
        return abs(predicted) < 1e-9
    return abs(predicted - expected) / abs(expected) <= tol


def _eval_one(pair):
    kpis = get_kpis(pair["ticker"], pair["form_type"], pair["fiscal_year"])
    if not kpis or kpis.get(pair["kpi_key"]) is None:
        return {"matched": False, "predicted_raw": None, "predicted_txt": "KPI not in database", "error": "missing_kpi"}

    currency = kpis.get("currency", "USD")
    eps = f"${kpis['eps_diluted']:.4f}" if kpis.get("eps_diluted") else "N/A"
    margin = f"{kpis['operating_margin']:.4%}" if kpis.get("operating_margin") else "N/A"
    kpi_block = "\n".join([
        f"  Revenue: {format_large_number(kpis.get('revenue'), currency)}",
        f"  Net Income: {format_large_number(kpis.get('net_income'), currency)}",
        f"  EPS (Diluted): {eps}",
        f"  Operating Income: {format_large_number(kpis.get('operating_income'), currency)}",
        f"  Operating Margin: {margin}",
    ])

    prompt = f"""You are a financial analyst. Use only the data below to answer.

{pair['ticker']} {pair['form_type']} FY{pair['fiscal_year']} Key Financial Data (SEC EDGAR, XBRL):
{kpi_block}

Question: {pair['question']}

Respond with the specific numerical value and unit only. Be concise."""

    try:
        resp = ollama.chat(model=OLLAMA_MODEL, messages=[{"role": "user", "content": prompt}], options=EVAL_OPTIONS)
        answer = resp["message"]["content"]
    except Exception as exc:
        return {"matched": False, "predicted_raw": None, "predicted_txt": f"LLM error: {exc}", "error": str(exc)}

    predicted = _extract_number(answer)
    return {"matched": _match(predicted, pair["expected_raw"]), "predicted_raw": predicted, "predicted_txt": answer[:200], "error": None}


def run_evaluation(max_pairs=None, delay=0.3):
    if not QA_PAIRS_PATH.exists():
        print("[EVAL] qa_pairs.json not found. Run generate_qa_pairs.py first")
        return {}

    try:
        ollama.list()
    except Exception as exc:
        print(f"[EVAL] Ollama is not reachable: {exc}")
        print("[EVAL] Start it with: sudo systemctl start ollama")
        return {}

    with open(QA_PAIRS_PATH) as f:
        pairs = json.load(f)
    if max_pairs:
        pairs = pairs[:max_pairs]

    print(f"[EVAL] model={OLLAMA_MODEL} temperature={EVAL_OPTIONS['temperature']} tolerance={EVAL_TOLERANCE:.0%} pairs={len(pairs)}\n")

    by_kpi = {}
    details = []
    for i, pair in enumerate(pairs, 1):
        kpi_key = pair["kpi_key"]
        print(f"[{i:>3}/{len(pairs)}] {pair['ticker']:<5} {kpi_key:<20} {pair['question'][:55]}")

        result = _eval_one(pair)
        if result["error"]:
            print(f"      error: {result['error']}")
        print(f"      {'OK' if result['matched'] else 'FAIL'} expected={pair['expected_raw']:.4g} got={result['predicted_raw']}")

        stats = by_kpi.setdefault(kpi_key, {"correct": 0, "total": 0})
        stats["total"] += 1
        stats["correct"] += int(result["matched"])
        details.append({**pair, **result})
        time.sleep(delay)

    per_kpi = {}
    total_correct = total_pairs = 0
    for k, v in by_kpi.items():
        per_kpi[k] = {"accuracy": v["correct"] / v["total"], "correct": v["correct"], "total": v["total"]}
        total_correct += v["correct"]
        total_pairs += v["total"]
    overall = total_correct / total_pairs if total_pairs else 0

    print(f"\n{'=' * 60}")
    print(f"EVALUATION RESULTS ({OLLAMA_MODEL}, tolerance {EVAL_TOLERANCE:.0%})")
    print("=" * 60)
    for k, s in per_kpi.items():
        filled = int(s["accuracy"] * 25)
        print(f"{k:<20} {s['accuracy']:>6.1%} [{'#' * filled}{'-' * (25 - filled)}] ({s['correct']}/{s['total']})")
    print("-" * 60)
    print(f"{'OVERALL':<20} {overall:>6.1%} ({total_correct}/{total_pairs})")
    print("=" * 60)

    report = {"overall_accuracy": overall, "total_pairs": total_pairs, "total_correct": total_correct, "per_kpi": per_kpi, "model": OLLAMA_MODEL, "temperature": EVAL_OPTIONS["temperature"], "tolerance": EVAL_TOLERANCE, "details": details}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / "eval_report.json"
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"[EVAL] Report saved -> {out_path}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the financial agent evaluation")
    parser.add_argument("--max", type=int, default=None, help="Max Q&A pairs to evaluate")
    parser.add_argument("--delay", type=float, default=0.3, help="Seconds between LLM calls")
    args = parser.parse_args()
    run_evaluation(max_pairs=args.max, delay=args.delay)
