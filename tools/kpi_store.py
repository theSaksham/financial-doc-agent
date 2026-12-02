import sqlite3
from contextlib import contextmanager
from config import KPI_DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS kpis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    form_type TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    revenue REAL,
    net_income REAL,
    eps_diluted REAL,
    operating_income REAL,
    operating_margin REAL,
    currency TEXT DEFAULT 'USD',
    cik TEXT,
    accession TEXT,
    filing_date TEXT,
    report_date TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(ticker, form_type, fiscal_year)
);
"""

_UPSERT = """
INSERT INTO kpis (
    ticker, form_type, fiscal_year,
    revenue, net_income, eps_diluted,
    operating_income, operating_margin, currency,
    cik, accession, filing_date, report_date
) VALUES (?,?,?, ?,?,?, ?,?,?, ?,?,?,?)
ON CONFLICT(ticker, form_type, fiscal_year) DO UPDATE SET
    revenue = excluded.revenue,
    net_income = excluded.net_income,
    eps_diluted = excluded.eps_diluted,
    operating_income = excluded.operating_income,
    operating_margin = excluded.operating_margin,
    currency = excluded.currency,
    cik = excluded.cik,
    accession = excluded.accession,
    filing_date = excluded.filing_date,
    report_date = excluded.report_date,
    created_at = CURRENT_TIMESTAMP
"""

@contextmanager
def _conn():
    con = sqlite3.connect(str(KPI_DB_PATH))
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db():
    with _conn() as con:
        con.executescript(_SCHEMA)

def upsert_kpis(ticker, form_type, fiscal_year, kpis, filing_meta=None):
    init_db()
    meta = filing_meta or {}
    row = (ticker.upper(), form_type, fiscal_year, kpis.get("revenue"), kpis.get("net_income"), kpis.get("eps_diluted"), kpis.get("operating_income"), kpis.get("operating_margin"), kpis.get("currency", "USD"), meta.get("cik"), meta.get("accession_nodash"), meta.get("filing_date"), meta.get("report_date"))
    with _conn() as con:
        con.execute(_UPSERT, row)
    print(f"[KPI_STORE] Saved {ticker} {form_type} FY{fiscal_year}")

def get_kpis(ticker, form_type, fiscal_year):
    init_db()
    with _conn() as con:
        row = con.execute("SELECT * FROM kpis WHERE ticker=? AND form_type=? AND fiscal_year=?", (ticker.upper(), form_type, fiscal_year)).fetchone()
    return dict(row) if row else None

def list_all_kpis():
    init_db()
    with _conn() as con:
        rows = con.execute("SELECT * FROM kpis ORDER BY ticker, form_type, fiscal_year").fetchall()
    return [dict(r) for r in rows]

def get_tickers():
    init_db()
    with _conn() as con:
        rows = con.execute("SELECT DISTINCT ticker FROM kpis ORDER BY ticker").fetchall()
    return [r["ticker"] for r in rows]
