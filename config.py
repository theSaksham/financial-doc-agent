from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
FILINGS_DIR = DATA_DIR / "filings"
CHROMA_DIR = DATA_DIR / "chroma_db"
KPI_DB_PATH = DATA_DIR / "kpi.db"

EVAL_DIR = BASE_DIR / "eval"
QA_PAIRS_PATH = EVAL_DIR / "qa_pairs.json"
RESULTS_DIR = EVAL_DIR / "results"

for _d in [DATA_DIR, FILINGS_DIR, CHROMA_DIR, RESULTS_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

OLLAMA_MODEL = "mistral"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

EDGAR_BASE_URL = "https://data.sec.gov"
EDGAR_ARCHIVES_URL = "https://www.sec.gov/Archives/edgar/data"
EDGAR_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
EDGAR_HEADERS = {"User-Agent": "FinancialDocAgent/1.0 research@finagent.local", "Accept-Encoding": "gzip, deflate"}

REVENUE_FIELDS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet"]
NET_INCOME_FIELDS = ["NetIncomeLoss", "ProfitLoss"]
EPS_FIELDS = ["EarningsPerShareDiluted", "EarningsPerShareBasic"]
OPERATING_INCOME_FIELDS = ["OperatingIncomeLoss"]

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200
TOP_K_RETRIEVAL = 5
MAX_FILING_BYTES = 3_000_000
EVAL_TOLERANCE = 0.01
