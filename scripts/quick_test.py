import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.graph import get_app, initial_state

KPI_KEYS = ["revenue", "net_income", "eps_diluted", "operating_margin"]


def _banner(title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def _print_result(result):
    print("\n-- KPIs A --")
    for k in KPI_KEYS:
        print(f"{k:<22}: {(result.get('kpis_a') or {}).get(k)}")

    if result.get("kpis_b"):
        print("\n-- KPIs B --")
        for k in KPI_KEYS:
            print(f"{k:<22}: {result['kpis_b'].get(k)}")

    if result.get("comparison"):
        print("\n-- Comparison --")
        print(result["comparison"]["summary_text"])

    print("\n-- Analyst Answer --")
    print(result.get("final_answer", "(no answer)")[:1500])

    if result.get("error"):
        print("\n-- ERROR --")
        print(result["error"])


def _run(app, state, out_path):
    result = app.invoke(state)
    _print_result(result)
    with open(out_path, "w") as f:
        json.dump({k: v for k, v in result.items() if k != "log"}, f, indent=2, default=str)
    print(f"\nFull result saved -> {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Full pipeline smoke test")
    parser.add_argument("--single-only", action="store_true", help="Only run the single-filing test")
    args = parser.parse_args()

    app = get_app()

    _banner("Test 1: single filing (AAPL 10-K FY2023)")
    question = "What was Apple's revenue and operating margin in FY2023? How does this compare to prior-year trends mentioned in the filing?"
    _run(app, initial_state("AAPL", "10-K", 2023, question), Path("data/quick_test_single.json"))

    if not args.single_only:
        _banner("Test 2: dual filing (AAPL vs MSFT 10-K FY2023)")
        question = "Compare Apple and Microsoft's revenue, net income, and operating margin in FY2023. Which company showed stronger profitability?"
        _run(app, initial_state("AAPL", "10-K", 2023, question, "MSFT", "10-K", 2023), Path("data/quick_test_dual.json"))

    _banner("All tests complete")


if __name__ == "__main__":
    main()
