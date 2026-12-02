import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from agents.ingestion_agent import run_ingestion


def main():
    parser = argparse.ArgumentParser(description="Ingest a single SEC filing")
    parser.add_argument("--ticker", default="AAPL", help="Ticker symbol (default: AAPL)")
    parser.add_argument("--year", default=2023, type=int, help="Fiscal year (default: 2023)")
    parser.add_argument("--form", default="10-K", help="Form type, 10-K only (default: 10-K)")
    args = parser.parse_args()

    print(f"\nIngesting {args.ticker} {args.form} FY{args.year}\n")
    result = run_ingestion(args.ticker, args.form, args.year, "a")

    print("\n" + "=" * 60)
    if result.get("error"):
        print(f"ERROR: {result['error']}")
    else:
        kpis = result.get("kpis_a") or {}
        print(f"Ingestion complete for {args.ticker} {args.form} FY{args.year}")
        print(f"Collection : {result.get('collection_a')}")
        print(f"Revenue    : {kpis.get('revenue')}")
        print(f"Net Income : {kpis.get('net_income')}")
        print(f"EPS        : {kpis.get('eps_diluted')}")
        print(f"Op. Margin : {kpis.get('operating_margin')}")
        print("\nLog:")
        for line in result.get("log", []):
            print(line)
    print("=" * 60)


if __name__ == "__main__":
    main()
