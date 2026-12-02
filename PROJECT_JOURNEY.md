# Financial Document Analysis Agent: Project Journey

## Why I built this

I wanted a project that demonstrated multi-agent orchestration in a domain where
the multi-agent pattern is actually *justified*, not bolted on for the sake of
the portfolio. Financial document analysis gave me that. The real analyst workflow
is sequential and parallel at the same time: gather data for company A, gather
data for company B, then synthesise a comparison. That maps naturally onto three
agents with typed state passing between them. It doesn't feel forced because it
isn't.

The other reason was SEC EDGAR. It's a genuinely underused public resource.
Every public company in the US files structured, machine-readable financial data
there, for free, with no API key. I wanted to build something on top of real
institutional data rather than a toy dataset.

---

## The decision that shaped everything: XBRL vs LLM for number extraction

Early in the design I assumed the interesting problem would be "how do I get
Mistral to reliably extract revenue figures from a 100-page HTML document?" Then
I found out about SEC EDGAR's Company Facts API, which returns every XBRL-tagged
value ever filed (revenue, net income, EPS, operating income) as clean JSON,
filterable by fiscal year and form type.

That changed the entire architecture. Using an LLM to parse "$383.29 billion"
out of HTML when the API hands you `383285000000` directly would be reaching for
the wrong tool. LLMs hallucinate numbers. XBRL values are legally filed.

So I split the system cleanly:
- **XBRL parser** owns all structured KPI extraction, no LLM involved
- **Mistral + RAG** owns narrative QA, trend reasoning, cross-company synthesis

The tradeoff is that this weakens the "AI extracts financial data" story slightly.
But it's the correct engineering decision, and I'd rather defend a good decision
than a bad one that produces flashier output.

---

## The fiscal year bug that taught me to read my own logs

When I first ran the ingestion pipeline for `AAPL --year 2023`, I saw this in
the output:

```
Found accession 0000320193-24-000123 (filed 2024-11-01, report date 2024-09-28)
Main document: aapl-20240928.htm
```

That's a FY2024 filing. I asked for FY2023. The eval then ran 34/34 at 100%
accuracy and I had to stop and think about why that was the right result for the
wrong reason.

The XBRL extractor passes `fy=2023` as an explicit filter when querying company
facts and doesn't rely on which HTML was downloaded. So the KPI numbers were
correct regardless. But the narrative text embedded into ChromaDB was from the
FY2024 annual report, not FY2023.

The bug was a one-line logic error in `find_filing()`. The `continue` statement
was inside the `if report_year == fiscal_year` block, which meant: if a filing
had a `report_date` that *didn't* match the target year, the code fell through to
a secondary `filing_date`-based check. For FY2024 (report date 2024-09-28, filed
2024-11-01), `filing_year` fell inside `(fiscal_year, fiscal_year + 1)` = (2023,
2024), so it matched incorrectly.

Fix was moving the `continue` one level out so the fallback only runs when
`report_date` is absent entirely.

What made this tricky to catch: the eval showed 100% accuracy even with the wrong
HTML, because the eval only tests XBRL KPI retrieval. A test suite that checked
RAG answer grounding against the correct year would have caught it.

---

## What the eval actually showed

For a while the eval said 34/34, and I explained that away. The model is handed the exact number in the prompt, so surely it just copies it back. I even wrote that up as the reason 100% was fine.

It wasn't. After a final cleanup I reran the full eval and got 31/34. Three misses, and two different causes.

The first was a bug in my scorer, not the model. Mistral answered "9.68 (USD) for the year 2023" and my number extractor grabbed 2023. The extractor also read a bare "0.298214" as 298214. I fixed it so decimals are matched before long integers and year-like numbers are skipped, then checked the new version against twenty real model answers. Exactly one score changed.

The second was sampling. Ollama does not use temperature 0 by default, so answers moved between runs and my earlier perfect scores were probably lucky draws. I now run the eval at temperature 0 with a fixed seed. Two full runs gave identical results, 31/34 (91.2%).

The misses that remain are real. All three are operating margin questions phrased indirectly. Asked "what percentage of revenue did AAPL convert to operating income", Mistral answered 39.38% when the table says 29.8%. Asked "how profitable was core operations", it returned the operating income figure for both companies. Questions that name the margin directly passed 2/2. Revenue, net income, EPS and operating income are 28/28.

So the eval does discriminate, and the score is lower and more believable than the one I started with. I would not have found the extractor bug or the sampling problem if I had stopped at 100%.

The fix for the margin misses is not a better prompt. Direct KPI questions should be answered from the KPI table without the model, and the model should only handle questions the table cannot answer. The harder eval, whether retrieval finds the right passage for a qualitative question, is still unmeasured.

---

## Warnings I hit and what they meant

**`XMLParsedAsHTMLWarning` from BeautifulSoup:** SEC 10-K filings since 2020 use
inline XBRL (iXBRL), which is technically XML embedded inside HTML. When lxml
parses them as HTML, BeautifulSoup complains. The parse still works correctly
(the structure is close enough to HTML that the soup is fine), but it meant I had
to understand what the data *actually is* before I could suppress the warning
confidently.

**`langgraph.__version__` AttributeError:** LangGraph 1.2.9 doesn't expose a
`__version__` attribute at the module level. Neither does the `ollama` package.
Both work perfectly, the verify script was wrong, not the packages. Fixed by
using `importlib.metadata.version()` which reads directly from the package
metadata regardless of what the module exposes.

**`get_sentence_embedding_dimension` FutureWarning:** sentence-transformers 5.x
renamed this to `get_embedding_dimension()`. Worth fixing but would never have
caused a runtime error.

Small things, but each one required understanding the underlying reason rather
than just silencing the output.

---

## A scope cut I made during final review

While checking the final folder I looked at the stored data instead of just the eval output. The 10-Q rows I had ingested while testing were inconsistent: the XBRL lookup was hardcoded to the first fiscal quarter, but the downloader picked the latest filing by report year. For AAPL the KPIs were the December 2022 quarter while the embedded text was the December 2023 quarter. Same pattern for MSFT.

Nothing in the eval would ever have caught this, because the eval only checks 10-K KPI retrieval. I removed 10-Q from the UI and CLI and documented 10-K as the supported scope. Quarterly support needs the quarter chosen explicitly and matched on period end date, which is a proper feature, not a patch.

The same review showed my fiscal year fix had never reached the stored data. The ingestion cache saw existing rows and skipped the re-download, so the 10-K collections still held the wrong year's text. Fixing the code and fixing the data are two separate steps, and I now rebuild the stores from scratch after any ingestion bug fix.

## What the demo screenshots exposed

I only trusted the UI after taking screenshots of real runs, and two problems came out of that.

The first was a rendering bug. Streamlit treats text between two dollar signs as LaTeX, and Mistral's answers are full of dollar amounts, so figures showed up as garbled math with the dollar signs missing. The fix was escaping dollar signs before passing the answer to `st.markdown`.

The second was wrong numbers in the narrative. On a single-filing question about Alphabet, the answer quoted revenue of $283 billion while the KPI table right above it said $307.39B. The model had picked last year's figure out of the retrieved filing text. In a GOOGL vs MSFT comparison, one run got the winner right but said Microsoft's operating income was "41.3% higher", when the real gap was 14.4 percentage points of operating margin. Rerunning the same question sometimes gave a correct answer, so the output is not stable.

This is the clearest limit of the design. The eval shows the structured KPI layer is exact, and it says nothing about how the narrative layer uses those numbers. I only published screenshots where the answer matched the table, and I wrote the limitation into the README: the KPI table is the source of truth.

The obvious next step is a grounding check. Parse every number in the generated answer and flag any that does not match a KPI value or a figure derived from one. That turns this weakness into a measurable metric, and it is a more honest eval than the current one.

## What I'd extend if I kept building this

The obvious next step is more filings. Right now I have 2 companies × 1 year.
Ingesting 5 companies × 3 years would give 150+ eval pairs and make the accuracy
number more meaningful. The ingestion pipeline handles this with no code changes,
just more CLI calls.

The more interesting extension is **time-series KPI tracking**: instead of
comparing two specific filings, give the agent a ticker and a date range and have
it build a multi-year trend view automatically. The XBRL data supports this; it's
an orchestration problem, not a data problem.

The RAG evaluation is also underdeveloped. Right now I only evaluate KPI
retrieval accuracy. I'd want to add: does the RAG correctly retrieve the MD&A
passage relevant to a given risk question? That requires a different kind of
ground truth (passage-level relevance labels) and is the genuinely hard part of
document QA.

---

## Eval results

Filings: AAPL 10-K FY2023, MSFT 10-K FY2023
Ground truth: SEC EDGAR XBRL Company Facts API
Q&A pairs: 34 (auto-generated)
Model: Mistral 7B via Ollama, temperature 0, two identical runs
Tolerance: 1% relative error

| KPI | Accuracy | Pairs |
|---|---|---|
| Revenue | 100% | 8/8 |
| Net Income | 100% | 8/8 |
| EPS (Diluted) | 100% | 6/6 |
| Operating Income | 100% | 6/6 |
| Operating Margin | 50% | 3/6 |
| **Overall** | **91.2%** | **31/34** |
