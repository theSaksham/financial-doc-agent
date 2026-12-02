import time
import requests
from config import EDGAR_BASE_URL, EDGAR_HEADERS, REVENUE_FIELDS, NET_INCOME_FIELDS, EPS_FIELDS, OPERATING_INCOME_FIELDS

def fetch_company_facts(cik):
    resp = requests.get(f"{EDGAR_BASE_URL}/api/xbrl/companyfacts/CIK{cik}.json", headers=EDGAR_HEADERS, timeout=60)
    resp.raise_for_status()
    time.sleep(0.12)
    return resp.json()

def _extract_field(facts, field_names, unit_type, form_type, fiscal_year, fiscal_period="FY"):
    us_gaap = facts.get("facts", {}).get("us-gaap", {})

    for field in field_names:
        if field not in us_gaap:
            continue
        entries = us_gaap[field].get("units", {}).get(unit_type)
        if not entries:
            continue

        matches = [e for e in entries if e.get("form") == form_type and e.get("fy") == fiscal_year and e.get("fp") == fiscal_period]
        if matches:
            matches.sort(key=lambda x: (x.get("end", ""), x.get("filed", "")))
            return float(matches[-1]["val"])
    return None

def extract_kpis(cik, form_type, fiscal_year):
    print(f"[XBRL] Fetching company facts (CIK {cik})")
    facts = fetch_company_facts(cik)

    revenue = _extract_field(facts, REVENUE_FIELDS, "USD", form_type, fiscal_year)
    net_income = _extract_field(facts, NET_INCOME_FIELDS, "USD", form_type, fiscal_year)
    eps = _extract_field(facts, EPS_FIELDS, "USD/shares", form_type, fiscal_year)
    operating_income = _extract_field(facts, OPERATING_INCOME_FIELDS, "USD", form_type, fiscal_year)
    operating_margin = operating_income / revenue if operating_income is not None and revenue else None

    print(f"[XBRL] revenue={revenue} net_income={net_income} eps={eps} operating_income={operating_income}")
    print(f"[XBRL] operating_margin={operating_margin}")
    return {"revenue": revenue, "net_income": net_income, "eps_diluted": eps, "operating_income": operating_income, "operating_margin": operating_margin, "currency": "USD", "source": "EDGAR_XBRL"}
