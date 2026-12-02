import operator
from typing import Annotated, Optional
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict
from agents.ingestion_agent import run_ingestion
from agents.comparator_agent import run_comparator


class FilingState(TypedDict):
    ticker_a: str
    form_type_a: str
    fiscal_year_a: int
    question: str

    ticker_b: Optional[str]
    form_type_b: Optional[str]
    fiscal_year_b: Optional[int]

    filing_meta_a: Optional[dict]
    kpis_a: Optional[dict]
    collection_a: Optional[str]

    filing_meta_b: Optional[dict]
    kpis_b: Optional[dict]
    collection_b: Optional[str]

    comparison: Optional[dict]
    final_answer: Optional[str]
    error: Optional[str]
    log: Annotated[list[str], operator.add]


def initial_state(ticker_a, form_type_a, fiscal_year_a, question, ticker_b=None, form_type_b=None, fiscal_year_b=None):
    return {
        "ticker_a": ticker_a,
        "form_type_a": form_type_a,
        "fiscal_year_a": fiscal_year_a,
        "question": question,
        "ticker_b": ticker_b,
        "form_type_b": form_type_b,
        "fiscal_year_b": fiscal_year_b,
        "filing_meta_a": None,
        "kpis_a": None,
        "collection_a": None,
        "filing_meta_b": None,
        "kpis_b": None,
        "collection_b": None,
        "comparison": None,
        "final_answer": None,
        "error": None,
        "log": [],
    }


def _node_ingest_a(state):
    print(f"\n[GRAPH] Agent A: {state['ticker_a']} {state['form_type_a']} FY{state['fiscal_year_a']}")
    return run_ingestion(state["ticker_a"], state["form_type_a"], state["fiscal_year_a"], "a")


def _node_ingest_b(state):
    print(f"\n[GRAPH] Agent B: {state['ticker_b']} {state['form_type_b']} FY{state['fiscal_year_b']}")
    return run_ingestion(state["ticker_b"], state["form_type_b"], state["fiscal_year_b"], "b")


def _node_comparator(state):
    print("\n[GRAPH] Agent C: comparator")
    return run_comparator(state)


def _route_after_a(state):
    if state.get("error"):
        return "comparator"
    if state.get("ticker_b"):
        return "ingest_b"
    return "comparator"


def build_graph():
    g = StateGraph(FilingState)
    g.add_node("ingest_a", _node_ingest_a)
    g.add_node("ingest_b", _node_ingest_b)
    g.add_node("comparator", _node_comparator)
    g.add_edge(START, "ingest_a")
    g.add_conditional_edges("ingest_a", _route_after_a, {"ingest_b": "ingest_b", "comparator": "comparator"})
    g.add_edge("ingest_b", "comparator")
    g.add_edge("comparator", END)
    return g.compile()


_app = None


def get_app():
    global _app
    if _app is None:
        _app = build_graph()
    return _app
