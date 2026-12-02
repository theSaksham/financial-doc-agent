# Financial Document Analysis Agent

A multi-agent LangGraph system that ingests SEC EDGAR filings, extracts structured financial KPIs via XBRL, and answers analyst-style questions grounded in the actual filing text.

## Architecture

```
START → ingest_a → [ingest_b] → comparator → END

Agent A / B  :  EDGAR download · XBRL KPI extraction · HTML chunking · ChromaDB embed
Agent C      :  RAG retrieval · numerical comparison · Mistral QA
```

## Stack

| Component      | Technology                        |
|----------------|-----------------------------------|
| Orchestration  | LangGraph StateGraph              |
| Filing data    | SEC EDGAR REST API (free)         |
| KPI extraction | EDGAR XBRL Company Facts API      |
| Text parsing   | BeautifulSoup4 + lxml             |
| Embeddings     | sentence-transformers (CPU)       |
| Vector store   | ChromaDB (persistent, per-filing) |
| KPI store      | SQLite                            |
| LLM            | Mistral 7B via Ollama (local)     |
| UI             | Streamlit                         |

## Screenshots

Two-company comparison (GOOGL vs MSFT, FY2023 10-K):

![Two-company comparison](screenshots/comparison.png)

Cross-period comparison (AAPL FY2022 vs FY2023) with the analyst answer:

![Cross-period comparison](screenshots/cross-period.png)
![Cross-period answer](screenshots/cross-period-answer.png)

Ingested filings database:

![Ingested filings](screenshots/database.png)

## Setup

```bash
conda create -n finagent python=3.11 -y
conda activate finagent
pip install -r requirements.txt
ollama pull mistral
python verify_setup.py
```

## Usage

```bash
# UI
streamlit run ui/app.py

# Evaluation
python eval/generate_qa_pairs.py
python eval/run_eval.py
python eval/run_eval.py --max 20
```

## Evaluation

Q&A pairs are generated from the XBRL values in the KPI database, so the ground truth is what the company filed with the SEC. Each question goes to Mistral 7B with that filing's KPI table in the prompt, and the number in the answer is compared to the XBRL value within 1%. There is no LLM-as-judge. Calls run at temperature 0, and two full runs gave identical results.

### Results: AAPL + MSFT FY2023 10-K (34 Q&A pairs)

| KPI | Accuracy | Pairs |
|---|---|---|
| Revenue | 100% | 8/8 |
| Net Income | 100% | 8/8 |
| EPS (Diluted) | 100% | 6/6 |
| Operating Income | 100% | 6/6 |
| Operating Margin | 50% | 3/6 |
| **Overall** | **91.2%** | **31/34** |

All three misses are operating margin questions phrased indirectly ("what percentage of revenue..." and "how profitable was..."). Mistral answered with the operating income figure or an invented percentage instead of the margin in the table. Questions that name the margin directly scored 2/2.

The eval tests structured KPI retrieval only. It does not test passage retrieval or the quality of the narrative answers.

## Scope and limitations

- US SEC filers only, 10-K annual filings only.
- KPIs come from XBRL, so numbers are exact. The LLM never extracts figures.
- The eval measures structured KPI retrieval, not passage-level RAG quality.
- 10-Q support was removed: quarterly XBRL facts and the downloaded filing could refer to different quarters.
- Narrative answers can occasionally cite figures from retrieved text instead of the KPI table, so treat the KPI table as the source of truth.

## Project Journey

See `PROJECT_JOURNEY.md` for all architectural decisions and tradeoffs.
