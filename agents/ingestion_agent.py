import traceback
from pathlib import Path
from tools.edgar_fetcher import download_filing
from tools.kpi_store import upsert_kpis, get_kpis
from tools.text_parser import parse_filing_html
from tools.vector_store import collection_exists, get_collection_name, upsert_chunks
from tools.xbrl_parser import extract_kpis


def run_ingestion(ticker, form_type, fiscal_year, slot):
    collection_name = get_collection_name(ticker, form_type, fiscal_year)
    log = []

    try:
        if form_type != "10-K":
            raise ValueError("only 10-K filings are supported")

        cached_kpis = get_kpis(ticker, form_type, fiscal_year)
        if cached_kpis and collection_exists(collection_name):
            msg = f"[INGEST-{slot.upper()}] Cache hit: {ticker} {form_type} FY{fiscal_year}, skipping download and embedding"
            print(msg)
            log.append(msg)
            meta = {"ticker": ticker, "form_type": form_type, "fiscal_year": fiscal_year}
            return {f"filing_meta_{slot}": meta, f"kpis_{slot}": cached_kpis, f"collection_{slot}": collection_name, "log": log}

        log.append(f"Downloading {ticker} {form_type} FY{fiscal_year} from EDGAR")
        filing_meta = download_filing(ticker, form_type, fiscal_year)
        log.append(f"Downloaded: {filing_meta['accession_dashed']} ({filing_meta['filing_date']})")

        log.append("Extracting XBRL KPIs")
        kpis = extract_kpis(filing_meta["cik"], form_type, fiscal_year)
        log.append(f"KPIs: revenue={kpis.get('revenue')}, net_income={kpis.get('net_income')}, eps={kpis.get('eps_diluted')}")
        upsert_kpis(ticker, form_type, fiscal_year, kpis, filing_meta)

        log.append("Parsing narrative HTML")
        chunks = parse_filing_html(Path(filing_meta["local_path"]))
        log.append(f"Produced {len(chunks)} text chunks")

        log.append(f"Embedding into ChromaDB collection '{collection_name}'")
        n_upserted = upsert_chunks(collection_name, chunks)
        log.append(f"Embedded {n_upserted} chunks")

        return {f"filing_meta_{slot}": filing_meta, f"kpis_{slot}": kpis, f"collection_{slot}": collection_name, "log": log}

    except Exception as exc:
        err = f"Ingestion failed [{ticker} {form_type} FY{fiscal_year}]: {exc}"
        print(f"\n[INGEST ERROR] {err}")
        traceback.print_exc()
        log.append(err)
        return {f"filing_meta_{slot}": None, f"kpis_{slot}": None, f"collection_{slot}": None, "error": err, "log": log}