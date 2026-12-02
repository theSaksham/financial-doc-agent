import json
import time
from pathlib import Path
import requests
from bs4 import BeautifulSoup
from config import FILINGS_DIR, EDGAR_BASE_URL, EDGAR_ARCHIVES_URL, EDGAR_COMPANY_TICKERS_URL, EDGAR_HEADERS

FORM_TYPES = ("10-K", "10-Q", "10-K/A", "10-Q/A")
_CIK_CACHE = {}


def _sleep():
    time.sleep(0.12)


def get_cik(ticker):
    ticker = ticker.upper().strip()
    if ticker in _CIK_CACHE:
        return _CIK_CACHE[ticker]

    resp = requests.get(EDGAR_COMPANY_TICKERS_URL, headers=EDGAR_HEADERS, timeout=30)
    resp.raise_for_status()
    _sleep()
    for entry in resp.json().values():
        _CIK_CACHE[entry["ticker"].upper()] = str(entry["cik_str"]).zfill(10)

    if ticker not in _CIK_CACHE:
        raise ValueError(f"Ticker '{ticker}' not found in SEC EDGAR. Check the symbol, e.g. use 'BRK-B' not 'BRK.B'")
    return _CIK_CACHE[ticker]


def _get_submissions(cik):
    resp = requests.get(f"{EDGAR_BASE_URL}/submissions/CIK{cik}.json", headers=EDGAR_HEADERS, timeout=30)
    resp.raise_for_status()
    _sleep()
    return resp.json()


def find_filing(cik, form_type, fiscal_year):
    recent = _get_submissions(cik)["filings"]["recent"]
    forms = recent["form"]
    filing_dates = recent["filingDate"]
    accessions = recent["accessionNumber"]
    report_dates = recent.get("reportDate", [""] * len(forms))

    candidates = []
    for i, form in enumerate(forms):
        if form != form_type:
            continue

        acc_dashed = accessions[i]
        filing_date = filing_dates[i]
        report_date = report_dates[i] if i < len(report_dates) else ""
        candidate = {"accession_nodash": acc_dashed.replace("-", ""), "accession_dashed": acc_dashed, "filing_date": filing_date, "report_date": report_date}

        if report_date:
            if int(report_date[:4]) == fiscal_year:
                candidates.append(candidate)
            continue

        filing_year = int(filing_date[:4])
        if form_type == "10-K" and filing_year in (fiscal_year, fiscal_year + 1):
            candidates.append(candidate)
        elif form_type == "10-Q" and filing_year == fiscal_year:
            candidates.append(candidate)

    if not candidates:
        return None
    candidates.sort(key=lambda x: x["filing_date"])
    return candidates[-1]


def _get_main_document(cik, acc_nodash, acc_dashed):
    base_url = f"{EDGAR_ARCHIVES_URL}/{int(cik)}/{acc_nodash}"

    resp = requests.get(f"{base_url}/{acc_dashed}-index.json", headers=EDGAR_HEADERS, timeout=30)
    _sleep()
    if resp.status_code == 200:
        try:
            for item in resp.json().get("directory", {}).get("item", []):
                name = item.get("name", "")
                if item.get("type", "") in FORM_TYPES and name.lower().endswith((".htm", ".html")):
                    return name
        except (json.JSONDecodeError, KeyError):
            pass

    resp = requests.get(f"{base_url}/{acc_dashed}-index.htm", headers=EDGAR_HEADERS, timeout=30)
    _sleep()
    if resp.status_code != 200:
        return None

    soup = BeautifulSoup(resp.text, "lxml")
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) >= 4 and cells[3].get_text(strip=True) in FORM_TYPES:
            link = cells[2].find("a")
            if link:
                filename = link.get("href", "").split("/")[-1]
                if filename.lower().endswith((".htm", ".html")):
                    return filename
    return None


def download_filing(ticker, form_type, fiscal_year):
    ticker = ticker.upper().strip()
    cache_key = f"{ticker}_{form_type.replace('-', '')}_{fiscal_year}"
    cache_meta = FILINGS_DIR / f"{cache_key}_meta.json"

    if cache_meta.exists():
        with open(cache_meta) as f:
            cached = json.load(f)
        if Path(cached["local_path"]).exists():
            print(f"[EDGAR] Cache hit: {cache_key}")
            return cached

    print(f"[EDGAR] Resolving CIK for {ticker}")
    cik = get_cik(ticker)
    print(f"[EDGAR] CIK = {cik}")

    print(f"[EDGAR] Searching for {form_type} FY{fiscal_year}")
    meta = find_filing(cik, form_type, fiscal_year)
    if meta is None:
        raise ValueError(f"No {form_type} found for {ticker} FY{fiscal_year} on EDGAR. Check the ticker and fiscal year")
    print(f"[EDGAR] Found accession {meta['accession_dashed']} (filed {meta['filing_date']}, report date {meta['report_date']})")

    main_doc = _get_main_document(cik, meta["accession_nodash"], meta["accession_dashed"])
    if main_doc is None:
        raise ValueError(f"Could not identify main document in filing {meta['accession_dashed']}")
    print(f"[EDGAR] Main document: {main_doc}")

    doc_url = f"{EDGAR_ARCHIVES_URL}/{int(cik)}/{meta['accession_nodash']}/{main_doc}"
    print(f"[EDGAR] Downloading {doc_url}")
    resp = requests.get(doc_url, headers=EDGAR_HEADERS, timeout=120, stream=True)
    resp.raise_for_status()
    _sleep()

    local_path = FILINGS_DIR / f"{cache_key}.htm"
    total_bytes = 0
    with open(local_path, "wb") as fh:
        for chunk in resp.iter_content(chunk_size=65_536):
            fh.write(chunk)
            total_bytes += len(chunk)
    print(f"[EDGAR] Saved {total_bytes / 1_048_576:.1f} MB -> {local_path.name}")

    result = {"ticker": ticker, "form_type": form_type, "fiscal_year": fiscal_year, "cik": cik, "accession_nodash": meta["accession_nodash"], "accession_dashed": meta["accession_dashed"], "filing_date": meta["filing_date"], "report_date": meta["report_date"], "local_path": str(local_path)}
    with open(cache_meta, "w") as f:
        json.dump(result, f, indent=2)
    return result
